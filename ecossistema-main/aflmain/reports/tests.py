from datetime import date
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.exceptions import ImproperlyConfigured
from django.test import TestCase, SimpleTestCase, override_settings
from django.urls import reverse

from .models import PDFReport
from .periods import calculate_period, InvalidReportPeriod
from .pdf_builder import format_metric_value, render_report_pdf
from .storage import PrivateReportStorage


class ReportPeriodTests(SimpleTestCase):
    def test_daily_period_is_single_day(self):
        self.assertEqual(
            calculate_period("day", date(2026, 11, 12), today=date(2026, 11, 29)),
            (date(2026, 11, 12), date(2026, 11, 12)),
        )

    def test_week_uses_monday_and_sunday(self):
        self.assertEqual(
            calculate_period("week", date(2026, 11, 25), today=date(2026, 11, 29)),
            (date(2026, 11, 23), date(2026, 11, 29)),
        )

    def test_month_and_year_stop_at_today(self):
        today = date(2026, 11, 29)
        self.assertEqual(calculate_period("month", today, today=today), (date(2026, 11, 1), today))
        self.assertEqual(calculate_period("year", today, today=today), (date(2026, 1, 1), today))

    def test_future_or_unknown_period_is_rejected(self):
        with self.assertRaises(InvalidReportPeriod):
            calculate_period("month", date(2026, 12, 1), today=date(2026, 11, 29))
        with self.assertRaises(InvalidReportPeriod):
            calculate_period("quarter", date(2026, 11, 1), today=date(2026, 11, 29))


class PDFRendererTests(SimpleTestCase):
    def test_value_format_preserves_unavailable_as_dash(self):
        self.assertEqual(format_metric_value({"status": "no_data", "value": 0, "unit": "currency"}), "—")
        self.assertEqual(format_metric_value({"status": "available", "value": "1234.5", "unit": "currency"}), "R$ 1.234,50")
        self.assertEqual(format_metric_value({"status": "available", "value": "12.5", "unit": "percent"}), "12,50%")

    def test_pdf_output_has_pdf_signature(self):
        content = render_report_pdf(
            user_name="Usuário de Teste",
            user_email="teste@example.com",
            period_label="Mês",
            start_date=date(2026, 11, 1),
            end_date=date(2026, 11, 29),
            platform="Marketplace A",
            niche="Casa",
            metrics=[{
                "key": "roi", "label": "ROI", "full_name": "Retorno sobre investimentos",
                "status": "available", "status_label": "Disponível", "value": 10,
                "unit": "percent", "help": "Retorno medido no ROI Manager.",
                "formula": "resultado operacional / investimento × 100",
                "source": "ROI Manager", "limitation": "Resultado operacional local.",
            }],
            generated_at="29/11/2026 12:00:00",
        )
        self.assertTrue(content.startswith(b"%PDF-"))
        self.assertGreater(len(content), 1000)


class PrivateStorageConfigurationTests(SimpleTestCase):
    def test_rejects_private_root_inside_public_media(self):
        base = Path(tempfile.gettempdir()) / "scallora-report-storage-test"
        with override_settings(
            MEDIA_ROOT=base / "media",
            STATIC_ROOT=base / "static",
            REPORTS_PRIVATE_ROOT=base / "media" / "private",
        ):
            with self.assertRaises(ImproperlyConfigured):
                PrivateReportStorage()

    def test_rejects_private_root_that_contains_public_roots(self):
        base = Path(tempfile.gettempdir()) / "scallora-report-storage-test"
        with override_settings(
            MEDIA_ROOT=base / "media",
            STATIC_ROOT=base / "static",
            REPORTS_PRIVATE_ROOT=base,
        ):
            with self.assertRaises(ImproperlyConfigured):
                PrivateReportStorage()


@override_settings(REPORTS_PROCESS_INLINE=False)
class ReportAccessTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(username="relatorio-owner", email="owner@example.com", password="StrongPass!123")
        self.other = user_model.objects.create_user(username="relatorio-other", email="other@example.com", password="StrongPass!123")
        self.report = PDFReport.objects.create(
            user=self.owner,
            period_type=PDFReport.PERIOD_MONTH,
            start_date=date(2026, 11, 1),
            end_date=date(2026, 11, 29),
            metric_keys=["roi"],
            status=PDFReport.STATUS_READY,
        )
        self.report.file.save("access-test.pdf", ContentFile(b"%PDF-1.4 private test"), save=True)

    def tearDown(self):
        if self.report.file and self.report.file.name:
            self.report.file.delete(save=False)

    def test_history_requires_login(self):
        response = self.client.get(reverse("reports:history"))
        self.assertEqual(response.status_code, 302)

    def test_owner_can_download_report(self):
        self.client.force_login(self.owner)
        response = self.client.get(reverse("reports:download", args=[self.report.pk]))
        try:
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response["Content-Type"], "application/pdf")
            self.assertIn("private, no-store", response["Cache-Control"])
        finally:
            response.close()

    def test_other_user_cannot_download_report(self):
        self.client.force_login(self.other)
        response = self.client.get(reverse("reports:download", args=[self.report.pk]))
        self.assertEqual(response.status_code, 404)

    def test_history_only_lists_current_user_reports(self):
        other_report = PDFReport.objects.create(
            user=self.other,
            period_type=PDFReport.PERIOD_DAY,
            start_date=date(2026, 11, 29),
            end_date=date(2026, 11, 29),
            metric_keys=["roi"],
        )
        self.client.force_login(self.owner)
        response = self.client.get(reverse("reports:history"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f"#{self.report.pk}")
        self.assertNotContains(response, f"#{other_report.pk}")

    def test_report_file_has_no_public_url(self):
        with self.assertRaises(ValueError):
            _ = self.report.file.url

    def test_deleting_report_removes_private_pdf_file(self):
        file_path = Path(self.report.file.path)
        self.assertTrue(file_path.exists())
        self.report.delete()
        self.assertFalse(file_path.exists())

    def test_generation_rejects_empty_metric_selection(self):
        self.client.force_login(self.owner)
        with patch("reports.views.timezone.localdate", return_value=date(2026, 11, 29)):
            response = self.client.post(reverse("reports:create"), {
                "period_type": "month",
                "reference_date": "2026-11-29",
                "report_platform": "",
                "report_niche": "",
            })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(PDFReport.objects.filter(user=self.owner).count(), 1)

    def test_generation_queues_only_allowed_selected_metrics(self):
        self.client.force_login(self.owner)
        with patch("reports.views.timezone.localdate", return_value=date(2026, 11, 29)):
            response = self.client.post(reverse("reports:create"), {
                "period_type": "month",
                "reference_date": "2026-11-29",
                "report_platform": "",
                "report_niche": "",
                "metrics": ["roi", "cpc"],
            })
        self.assertEqual(response.status_code, 302)
        report = PDFReport.objects.filter(user=self.owner).order_by("-pk").first()
        self.assertIsNotNone(report)
        self.assertEqual(report.metric_keys, ["roi", "cpc"])
        self.assertEqual(report.status, PDFReport.STATUS_QUEUED)
        self.assertEqual(report.start_date, date(2026, 11, 1))
        self.assertEqual(report.end_date, date(2026, 11, 29))

    def test_generation_rejects_unknown_metric_key(self):
        self.client.force_login(self.owner)
        with patch("reports.views.timezone.localdate", return_value=date(2026, 11, 29)):
            self.client.post(reverse("reports:create"), {
                "period_type": "day",
                "reference_date": "2026-11-29",
                "report_platform": "",
                "report_niche": "",
                "metrics": ["__arbitrary_metric__"],
            })
        self.assertEqual(PDFReport.objects.filter(user=self.owner).count(), 1)

    def test_failed_report_can_be_requeued_by_owner(self):
        self.report.status = PDFReport.STATUS_FAILED
        self.report.error_message = "Falha na geração (RuntimeError)."
        self.report.save(update_fields=["status", "error_message", "updated_at"])
        self.client.force_login(self.owner)
        response = self.client.post(reverse("reports:retry", args=[self.report.pk]))
        self.assertEqual(response.status_code, 302)
        self.report.refresh_from_db()
        self.assertEqual(self.report.status, PDFReport.STATUS_QUEUED)

    def test_other_user_cannot_retry_report(self):
        self.report.status = PDFReport.STATUS_FAILED
        self.report.save(update_fields=["status", "updated_at"])
        self.client.force_login(self.other)
        response = self.client.post(reverse("reports:retry", args=[self.report.pk]))
        self.assertEqual(response.status_code, 404)
