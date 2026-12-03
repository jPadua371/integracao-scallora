from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import PerfilUsuario

User = get_user_model()


class AdvancedMetricCatalogPureTests(SimpleTestCase):
    def test_catalog_projects_the_central_snapshot_without_recalculating(self):
        from core.analytics import build_advanced_metrics_catalog

        snapshot = {"metrics": {
            "roi": {"value": Decimal("25.50"), "status": "available", "unit": "percent", "source": "test"},
            "checkout_rate": {"value": None, "status": "insufficient_data", "unit": "percent"},
        }}
        catalog = build_advanced_metrics_catalog(snapshot)
        self.assertEqual(len(catalog), 12)
        by_key = {item["key"]: item for item in catalog}
        self.assertEqual(by_key["roi"]["value"], Decimal("25.50"))
        self.assertEqual(by_key["roi"]["status"], "available")
        self.assertIsNone(by_key["checkout_rate"]["value"])
        self.assertEqual(by_key["checkout_rate"]["status"], "insufficient_data")
        self.assertEqual(by_key["products_sold"]["status"], "insufficient_data")
        self.assertEqual(by_key["net_profit"]["status"], "insufficient_data")

    def test_catalog_has_full_names_and_contextual_help_for_every_metric(self):
        from core.metrics import ADVANCED_METRIC_CATALOG

        self.assertEqual(len(ADVANCED_METRIC_CATALOG), 12)
        for metric in ADVANCED_METRIC_CATALOG:
            with self.subTest(metric=metric["key"]):
                self.assertTrue(metric["full_name"].strip())
                self.assertTrue(metric["help"].strip())
                self.assertTrue(metric["formula_help"].strip())


class AdvancedMetricsViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="advanced-owner", email="advanced@example.com", password="StrongPass123!"
        )
        PerfilUsuario.objects.create(owner=self.user, onboarding_completed=True)

    def test_advanced_page_requires_authentication(self):
        response = self.client.get(reverse("advanced_metrics"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)

    def test_advanced_page_displays_all_requested_indicators_and_help(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("advanced_metrics"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["advanced_metrics"]), 12)
        for label in ("ROI", "Taxa de checkout", "Taxa de conversão", "Valor investido",
                      "Quantidade de produtos vendidos", "Lucro líquido", "Faturamento bruto",
                      "Quantidade de links ativos", "CPC", "CPA", "Cliques totais", "Taxa de reembolso"):
            with self.subTest(label=label):
                self.assertContains(response, label)
        self.assertContains(response, "metric-help")
        self.assertContains(response, "DEC-02")
        self.assertContains(response, "Não existe evento/modelo transversal de checkout")

    def test_advanced_page_reuses_global_period_filter(self):
        self.client.force_login(self.user)
        today = timezone.localdate()
        response = self.client.get(reverse("advanced_metrics"), {
            "start_date": today.replace(day=1).isoformat(),
            "end_date": today.isoformat(),
            "all_time": "0",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["dashboard_filters"]["start_date"], today.replace(day=1))
        self.assertEqual(response.context["dashboard_filters"]["end_date"], today)
