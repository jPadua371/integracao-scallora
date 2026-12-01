"""Endpoints autenticados para criar, listar, baixar e repetir relatórios."""
from datetime import date
from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.http import QueryDict

from core.metrics import ADVANCED_METRIC_CATALOG
from core.panorama import parse_dashboard_filters

from .models import PDFReport
from .periods import InvalidReportPeriod, calculate_period
from .services import process_report, retry_report


ALLOWED_METRIC_KEYS = tuple(item["key"] for item in ADVANCED_METRIC_CATALOG)


def _parse_reference_date(value, today):
    try:
        parsed = date.fromisoformat(str(value or "").strip())
    except (TypeError, ValueError):
        raise InvalidReportPeriod("Informe uma data de referência válida.")
    if parsed > today:
        raise InvalidReportPeriod("A data de referência não pode estar no futuro.")
    return parsed


def _advanced_redirect(start_date, end_date, platform, niche):
    params = {
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
    }
    if platform:
        params["platform"] = platform
    if niche:
        params["niche"] = niche
    return f"{reverse('advanced_metrics')}?{urlencode(params)}#pdf-reports"


@login_required
@require_POST
def create_report(request):
    today = timezone.localdate()
    period_type = (request.POST.get("period_type") or "").strip()
    try:
        reference_date = _parse_reference_date(request.POST.get("reference_date"), today)
        start_date, end_date = calculate_period(period_type, reference_date, today=today)
    except InvalidReportPeriod as exc:
        messages.error(request, str(exc))
        return redirect("advanced_metrics")

    selected_keys = list(dict.fromkeys(request.POST.getlist("metrics")))
    if not selected_keys:
        messages.error(request, "Selecione pelo menos uma métrica para gerar o PDF.")
        return redirect("advanced_metrics")
    invalid_keys = set(selected_keys) - set(ALLOWED_METRIC_KEYS)
    if invalid_keys:
        messages.error(request, "A seleção contém uma métrica inválida. Atualize a tela e tente novamente.")
        return redirect("advanced_metrics")
    selected_keys = [key for key in ALLOWED_METRIC_KEYS if key in set(selected_keys)]

    filter_params = QueryDict("", mutable=True)
    filter_params["start_date"] = start_date.isoformat()
    filter_params["end_date"] = end_date.isoformat()
    filter_params["platform"] = request.POST.get("report_platform", "")
    filter_params["niche"] = request.POST.get("report_niche", "")
    filters = parse_dashboard_filters(filter_params, request.user)
    if filters["errors"]:
        for error in filters["errors"]:
            messages.error(request, error)
        return redirect("advanced_metrics")

    report = PDFReport.objects.create(
        user=request.user,
        period_type=period_type,
        start_date=start_date,
        end_date=end_date,
        platform=filters["platform"],
        niche=filters["niche"],
        metric_keys=selected_keys,
        status=PDFReport.STATUS_QUEUED,
    )

    if getattr(settings, "REPORTS_PROCESS_INLINE", True):
        if process_report(report.pk):
            messages.success(request, "Relatório PDF gerado. O download está disponível no histórico.")
        else:
            messages.warning(request, "A solicitação foi registrada, mas a geração falhou. Você pode tentar novamente no histórico.")
    else:
        messages.info(request, "Relatório registrado na fila. O processamento será feito pelo worker configurado.")

    return redirect(_advanced_redirect(start_date, end_date, filters["platform"], filters["niche"]))


@login_required
def report_history(request):
    queryset = PDFReport.objects.filter(user=request.user).order_by("-requested_at", "-pk")
    reports_page = Paginator(queryset, 20).get_page(request.GET.get("page"))
    return render(request, "reports/history.html", {"reports_page": reports_page})


@login_required
def download_report(request, report_id):
    report = get_object_or_404(PDFReport, pk=report_id, user=request.user)
    if not report.is_downloadable:
        raise Http404("Relatório ainda não está disponível.")
    try:
        report.file.open("rb")
    except (FileNotFoundError, OSError, ValueError):
        raise Http404("Arquivo de relatório não encontrado.")

    response = FileResponse(
        report.file,
        as_attachment=True,
        filename=f"scallora-relatorio-{report.pk}.pdf",
        content_type="application/pdf",
    )
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@login_required
@require_POST
def retry_report_view(request, report_id):
    report = get_object_or_404(PDFReport, pk=report_id, user=request.user)
    if not retry_report(report.pk, request.user):
        messages.error(request, "Somente relatórios próprios com falha podem ser reenfileirados.")
        return redirect("reports:history")
    if getattr(settings, "REPORTS_PROCESS_INLINE", True):
        if process_report(report.pk):
            messages.success(request, "Relatório regenerado com sucesso.")
        else:
            messages.warning(request, "A nova tentativa falhou. Consulte o status e tente novamente mais tarde.")
    else:
        messages.info(request, "Relatório reenfileirado para o worker.")
    return redirect("reports:history")
