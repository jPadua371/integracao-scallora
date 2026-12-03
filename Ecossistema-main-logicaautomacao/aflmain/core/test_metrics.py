from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from core.metrics import percentage, roi_percentage, safe_ratio

User = get_user_model()


class CentralMetricFormulaTests(SimpleTestCase):
    def test_percentage_uses_half_up_and_two_decimal_places(self):
        self.assertEqual(percentage(1, 6), Decimal("16.67"))
        self.assertEqual(percentage(1, 8), Decimal("12.50"))

    def test_ratio_rejects_missing_or_zero_denominator(self):
        self.assertIsNone(safe_ratio(None, 2))
        self.assertIsNone(safe_ratio(2, None))
        self.assertIsNone(safe_ratio(2, 0))

    def test_roi_uses_net_profit_over_investment(self):
        self.assertEqual(roi_percentage(Decimal("150"), Decimal("300")), Decimal("50.00"))
        self.assertEqual(roi_percentage(Decimal("-30"), Decimal("300")), Decimal("-10.00"))
        self.assertIsNone(roi_percentage(Decimal("100"), Decimal("0")))


class MetricsSnapshotTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="metrics-owner", email="metrics@example.com", password="StrongPass123!"
        )

    def _create_cpa_data(self, *, spend="80.00", clicks=40, conversions=4, impressions=500):
        from cpa.models import Campaign, PerformanceRecord

        campaign = Campaign.objects.create(user=self.user, name="Campanha métricas")
        return PerformanceRecord.objects.create(
            user=self.user,
            campaign=campaign,
            date=timezone.localdate(),
            spend=Decimal(spend),
            clicks=clicks,
            conversions=conversions,
            impressions=impressions,
        )

    def _create_roi_data(self, *, amount="120.00", sale_value="350.00", order_id="order-01", investment="20.00"):
        from financeiro.models import Commission, Expense, Marketplace

        marketplace = Marketplace.objects.create(user=self.user, name="Marketplace métricas")
        commission = Commission.objects.create(
            user=self.user,
            marketplace=marketplace,
            amount=Decimal(amount),
            sale_value=Decimal(sale_value) if sale_value is not None else None,
            order_id=order_id,
            commission_date=timezone.localdate(),
            status="approved",
        )
        Expense.objects.create(
            user=self.user,
            description="Investimento de teste",
            amount=Decimal(investment),
            date=timezone.localdate(),
        )
        return commission

    def test_snapshot_keeps_cpa_roi_and_ltv_as_separate_sources(self):
        from core.analytics import build_metrics_snapshot
        from ltv.models import Acquisition, Commission as LTVCommission

        self._create_cpa_data(spend="80.00", clicks=40, conversions=4, impressions=500)
        self._create_roi_data(amount="120.00", sale_value="350.00", investment="20.00")
        acquisition = Acquisition.objects.create(
            user=self.user,
            external_reference="ltv-acq-001",
            acquired_at=timezone.now(),
            attribution_method="external_id",
        )
        LTVCommission.objects.create(
            user=self.user,
            acquisition=acquisition,
            amount=Decimal("45.00"),
            status="approved",
            sale_date=timezone.now(),
        )

        snapshot = build_metrics_snapshot(self.user)
        metrics = snapshot["metrics"]

        self.assertEqual(metrics["cpc"]["value"], Decimal("2.00"))
        self.assertEqual(metrics["cpa"]["value"], Decimal("20.00"))
        self.assertEqual(metrics["ctr"]["value"], Decimal("8.00"))
        self.assertEqual(metrics["click_to_conversion_rate"]["value"], Decimal("10.00"))
        self.assertEqual(metrics["roi"]["value"], Decimal("500.00"))
        self.assertEqual(metrics["net_profit_roi"]["value"], Decimal("100.00"))
        self.assertEqual(metrics["ltv"]["value"], Decimal("45.00"))
        self.assertEqual(metrics["gross_revenue"]["value"], Decimal("350.00"))
        # O investimento CPA (R$ 80) não é somado ao investimento ROI (R$ 20).
        self.assertEqual(snapshot["domains"]["roi"]["investment"], Decimal("20.00"))

    def test_missing_visitors_and_checkouts_are_not_inferred_from_clicks(self):
        from core.analytics import build_metrics_snapshot

        self._create_cpa_data()
        snapshot = build_metrics_snapshot(self.user)
        self.assertIsNone(snapshot["metrics"]["checkout_rate"]["value"])
        self.assertEqual(snapshot["metrics"]["checkout_rate"]["status"], "insufficient_data")
        self.assertIsNone(snapshot["metrics"]["visitor_conversion_rate"]["value"])
        self.assertEqual(snapshot["metrics"]["visitor_conversion_rate"]["status"], "insufficient_data")
        self.assertEqual(snapshot["metrics"]["click_to_conversion_rate"]["value"], Decimal("10.00"))

    def test_ctr_is_not_calculated_if_any_record_lacks_impressions(self):
        from cpa.models import Campaign, PerformanceRecord
        from core.analytics import build_metrics_snapshot

        campaign = Campaign.objects.create(user=self.user, name="Campanha parcial")
        PerformanceRecord.objects.create(
            user=self.user, campaign=campaign, date=date.today(),
            spend=Decimal("10.00"), clicks=10, conversions=1, impressions=100,
        )
        PerformanceRecord.objects.create(
            user=self.user, campaign=campaign, date=date.today(),
            spend=Decimal("10.00"), clicks=5, conversions=1, impressions=None,
        )
        metric = build_metrics_snapshot(self.user)["metrics"]["ctr"]
        self.assertIsNone(metric["value"])
        self.assertEqual(metric["status"], "insufficient_data")

    def test_sales_metrics_require_stable_id_and_sale_value_for_every_approved_row(self):
        from core.analytics import build_metrics_snapshot
        from financeiro.models import Commission, Marketplace

        marketplace = Marketplace.objects.create(user=self.user, name="Marketplace incompleto")
        Commission.objects.create(
            user=self.user, marketplace=marketplace, amount=Decimal("20.00"),
            sale_value=Decimal("100.00"), order_id="order-good", status="approved",
        )
        Commission.objects.create(
            user=self.user, marketplace=marketplace, amount=Decimal("10.00"),
            sale_value=None, order_id="", transaction_id="", status="approved",
        )
        snapshot = build_metrics_snapshot(self.user)
        self.assertIsNone(snapshot["metrics"]["gross_revenue"]["value"])
        self.assertEqual(snapshot["metrics"]["gross_revenue"]["status"], "insufficient_data")
        self.assertIsNone(snapshot["metrics"]["average_ticket"]["value"])

    def test_active_links_require_confirmed_status_and_nonempty_url(self):
        from core.analytics import build_metrics_snapshot
        from core.models import Afiliado, Produto

        confirmed = Produto.objects.create(owner=self.user, categoria="Tecnologia", nome="Link ativo", url_produto="https://example.com/p/active")
        pending = Produto.objects.create(owner=self.user, categoria="Tecnologia", nome="Link pendente", url_produto="https://example.com/p/pending")
        Afiliado.objects.create(produto=confirmed, status="OK", link_afiliado="https://example.com/a/active")
        Afiliado.objects.create(produto=pending, status="REVISAR", link_afiliado="https://example.com/a/pending")
        metric = build_metrics_snapshot(self.user)["metrics"]["active_affiliate_links"]
        self.assertEqual(metric["value"], 1)


    def test_zero_denominator_is_undefined_but_an_empty_source_is_no_data(self):
        from core.analytics import build_metrics_snapshot

        empty = build_metrics_snapshot(self.user)["metrics"]
        self.assertEqual(empty["cpc"]["status"], "no_data")
        self.assertEqual(empty["total_clicks"]["status"], "no_data")

        self._create_cpa_data(spend="10.00", clicks=0, conversions=0, impressions=0)
        snapshot = build_metrics_snapshot(self.user)["metrics"]
        self.assertEqual(snapshot["cpc"]["status"], "undefined")
        self.assertEqual(snapshot["cpa"]["status"], "undefined")
        self.assertEqual(snapshot["click_to_conversion_rate"]["status"], "undefined")
        self.assertEqual(snapshot["ctr"]["status"], "undefined")
        self.assertEqual(snapshot["total_clicks"]["status"], "available")
        self.assertEqual(snapshot["total_clicks"]["value"], 0)

    def test_roi_is_not_reported_as_complete_when_a_financial_input_is_missing(self):
        from core.analytics import build_metrics_snapshot
        from financeiro.models import Commission, Marketplace

        marketplace = Marketplace.objects.create(user=self.user, name="Marketplace sem despesas")
        Commission.objects.create(
            user=self.user, marketplace=marketplace, amount=Decimal("50.00"),
            order_id="order-no-expense", status="approved",
        )
        metrics = build_metrics_snapshot(self.user)["metrics"]
        self.assertEqual(metrics["investment"]["status"], "no_data")
        self.assertEqual(metrics["roi"]["status"], "insufficient_data")
        self.assertEqual(metrics["net_profit_roi"]["status"], "insufficient_data")
        self.assertIsNone(metrics["net_profit_roi"]["value"])

    def test_ltv_requires_at_least_one_attributed_approved_commission(self):
        from core.analytics import build_metrics_snapshot
        from ltv.models import Acquisition

        Acquisition.objects.create(
            user=self.user, external_reference="acq-without-commission",
            acquired_at=timezone.now(), attribution_method="external_id",
        )
        metric = build_metrics_snapshot(self.user)["metrics"]["ltv"]
        self.assertEqual(metric["status"], "insufficient_data")
        self.assertIsNone(metric["value"])


    def test_roi_niche_filter_limits_both_commissions_and_expenses(self):
        from core.analytics import build_metrics_snapshot
        from financeiro.models import Commission, Expense, Marketplace, Product

        marketplace = Marketplace.objects.create(user=self.user, name="Marketplace nicho")
        electronics = Product.objects.create(user=self.user, marketplace=marketplace, name="Produto A", category="Eletrônicos")
        home = Product.objects.create(user=self.user, marketplace=marketplace, name="Produto B", category="Casa")
        Commission.objects.create(
            user=self.user, marketplace=marketplace, product=electronics, amount=Decimal("100.00"),
            sale_value=Decimal("200.00"), order_id="order-electronics", status="approved",
        )
        Commission.objects.create(
            user=self.user, marketplace=marketplace, product=home, amount=Decimal("40.00"),
            sale_value=Decimal("90.00"), order_id="order-home", status="approved",
        )
        Expense.objects.create(user=self.user, description="Custo Eletrônicos", amount=Decimal("20.00"), product=electronics)
        Expense.objects.create(user=self.user, description="Custo Casa", amount=Decimal("10.00"), product=home)

        snapshot = build_metrics_snapshot(self.user, roi_niche="Eletrônicos")
        self.assertEqual(snapshot["domains"]["roi"]["approved"], Decimal("100.00"))
        self.assertEqual(snapshot["domains"]["roi"]["investment"], Decimal("20.00"))
        self.assertEqual(snapshot["metrics"]["gross_revenue"]["value"], Decimal("200.00"))
        self.assertEqual(snapshot["scopes"]["roi"]["niche"], "Eletrônicos")

    def test_refund_rate_is_not_guessed_without_approved_formula(self):
        from core.analytics import build_metrics_snapshot

        metric = build_metrics_snapshot(self.user)["metrics"]["refund_rate"]
        self.assertIsNone(metric["value"])
        self.assertEqual(metric["status"], "insufficient_data")
        self.assertIn("não determina", metric["limitation"])


    def test_home_kpis_expose_ad_spend_and_conversion_states(self):
        from core.analytics import build_metrics_snapshot

        empty = build_metrics_snapshot(self.user)["metrics"]
        self.assertEqual(empty["ad_spend"]["status"], "no_data")
        self.assertIsNone(empty["ad_spend"]["value"])
        self.assertEqual(empty["total_conversions"]["status"], "no_data")

        self._create_cpa_data(spend="0.00", clicks=0, conversions=0, impressions=0)
        populated = build_metrics_snapshot(self.user)["metrics"]
        self.assertEqual(populated["ad_spend"]["status"], "available")
        self.assertEqual(populated["ad_spend"]["value"], Decimal("0.00"))
        self.assertEqual(populated["total_conversions"]["status"], "available")
        self.assertEqual(populated["total_conversions"]["value"], 0)

