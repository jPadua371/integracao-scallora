"""Fila persistente e geração dos relatórios PDF."""
import logging
from datetime import timedelta
from uuid import uuid4

from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone

from .models import PDFReport
from .pdf_builder import render_report_pdf
from .periods import PERIOD_LABELS

logger = logging.getLogger(__name__)


class ReportGenerationError(RuntimeError):
    pass


def _catalog_metrics(report):
    # Import local para manter o app de relatórios desacoplado durante o startup.
    from core.analytics import build_advanced_metrics_catalog, build_metrics_snapshot

    snapshot = build_metrics_snapshot(
        report.user,
        start_date=report.start_date,
        end_date=report.end_date,
        platform_label=report.platform or None,
        niche=report.niche or None,
        include_cpa_details=False,
        cpa_default_last_30_days=False,
    )
    catalog = build_advanced_metrics_catalog(snapshot)
    selected = set(report.metric_keys or [])
    return [item for item in catalog if item.get("key") in selected]


def _claim_report(report_id):
    with transaction.atomic():
        report = PDFReport.objects.select_for_update().filter(pk=report_id).first()
        if report is None or report.status != PDFReport.STATUS_QUEUED:
            return None
        report.status = PDFReport.STATUS_PROCESSING
        report.attempt_count += 1
        report.error_message = ""
        report.save(update_fields=["status", "attempt_count", "error_message", "updated_at"])
        return report.pk


def process_report(report_id):
    """Processa um relatório enfileirado; seguro contra dois workers concorrentes."""
    claimed_id = _claim_report(report_id)
    if claimed_id is None:
        return False

    report = PDFReport.objects.select_related("user").get(pk=claimed_id)
    try:
        metrics = _catalog_metrics(report)
        user_name = report.user.get_full_name().strip() or report.user.get_username()
        period_label = PERIOD_LABELS.get(report.period_type, "Período")
        if report.period_type == PDFReport.PERIOD_WEEK:
            period_label = "Semana"
        generated_at = timezone.localtime(timezone.now()).strftime("%d/%m/%Y %H:%M:%S")
        pdf_bytes = render_report_pdf(
            user_name=user_name,
            user_email=report.user.email,
            period_label=period_label,
            start_date=report.start_date,
            end_date=report.end_date,
            platform=report.platform,
            niche=report.niche,
            metrics=metrics,
            generated_at=generated_at,
        )
        if not pdf_bytes.startswith(b"%PDF-"):
            raise ReportGenerationError("O renderizador não retornou um PDF válido.")

        if report.file and report.file.name:
            report.file.delete(save=False)
        filename = f"scallora-relatorio-{report.pk}-{uuid4().hex}.pdf"
        report.file.save(filename, ContentFile(pdf_bytes), save=False)
        report.status = PDFReport.STATUS_READY
        report.generated_at = timezone.now()
        report.error_message = ""
        report.save(update_fields=["file", "status", "generated_at", "error_message", "updated_at"])
        return True
    except Exception as exc:  # falha deve permanecer rastreável e permitir retry
        logger.exception("Falha ao gerar relatório PDF id=%s user_id=%s", report.pk, report.user_id)
        if report.file and report.file.name:
            try:
                report.file.delete(save=False)
            except OSError:
                logger.exception("Falha ao limpar arquivo parcial do relatório id=%s", report.pk)
        report.status = PDFReport.STATUS_FAILED
        report.error_message = f"Falha na geração ({type(exc).__name__})."[:500]
        report.save(update_fields=["file", "status", "error_message", "updated_at"])
        return False


def retry_report(report_id, user):
    """Reenfileira somente relatório próprio que esteja em falha."""
    with transaction.atomic():
        report = PDFReport.objects.select_for_update().filter(pk=report_id, user=user).first()
        if report is None or report.status != PDFReport.STATUS_FAILED:
            return False
        if report.file and report.file.name:
            report.file.delete(save=False)
        report.status = PDFReport.STATUS_QUEUED
        report.generated_at = None
        report.error_message = ""
        report.save(update_fields=["file", "status", "generated_at", "error_message", "updated_at"])
    return True


def process_pending_reports(*, limit=25, requeue_stale_minutes=60):
    """Processa fila pendente e recupera jobs travados com lease vencida."""
    now = timezone.now()
    stale_before = now - timedelta(minutes=max(1, int(requeue_stale_minutes)))
    PDFReport.objects.filter(
        status=PDFReport.STATUS_PROCESSING,
        updated_at__lt=stale_before,
    ).update(status=PDFReport.STATUS_QUEUED, updated_at=now)

    pending_ids = list(
        PDFReport.objects.filter(status=PDFReport.STATUS_QUEUED)
        .order_by("requested_at", "pk")
        .values_list("pk", flat=True)[:max(1, int(limit))]
    )
    completed = failed_or_skipped = 0
    for report_id in pending_ids:
        if process_report(report_id):
            completed += 1
        else:
            failed_or_skipped += 1
    return {"found": len(pending_ids), "completed": completed, "failed_or_skipped": failed_or_skipped}
