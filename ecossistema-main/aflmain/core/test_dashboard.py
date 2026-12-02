from datetime import datetime, time, timedelta
from decimal import Decimal
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.test import TestCase, SimpleTestCase
from django.urls import reverse
from django.utils import timezone

from core.models import PerfilUsuario

User = get_user_model()


class PanoramaPureLogicTests(SimpleTestCase):
    def test_financial_thermometer_red_yellow_and_green_thresholds(self):
        from core.panorama import _build_financial_thermometer

        today = timezone.localdate()
        month_start = today.replace(day=1)
        profile = SimpleNamespace(
            meta_retorno_mensal=Decimal("200.00"),
            meta_investimento_mensal=Decimal("150.00"),
        )
        filters = {"start_date": month_start, "end_date": today}

        cases = [
            ("red", "100.00", "150.00"),
            ("yellow", "175.00", "150.00"),
            ("green", "250.00", "150.00"),
        ]
        for expected_tone, returned, cost in cases:
            with self.subTest(tone=expected_tone):
                snapshot = {"domains": {"roi": {
                    "approved_count": 1,
                    "expense_count": 1,
                    "approved": Decimal(returned),
                    "investment": Decimal(cost),
                    "niche_scope_incomplete": False,
                }}}
                result = _build_financial_thermometer(snapshot, profile, filters)
                self.assertEqual(result["status"], "available")
                self.assertEqual(result["tone"], expected_tone)

    def test_monthly_thermometer_refuses_cross_month_period(self):
        from core.panorama import _build_financial_thermometer

        today = timezone.localdate()
        next_month = (today.replace(day=28) + timedelta(days=4)).replace(day=1)
        snapshot = {"domains": {"roi": {"approved_count": 1, "expense_count": 1}}}
        profile = SimpleNamespace(meta_retorno_mensal=Decimal("200.00"), meta_investimento_mensal=None)
        result = _build_financial_thermometer(snapshot, profile, {
            "start_date": today.replace(day=1), "end_date": next_month,
        })
        self.assertEqual(result["status"], "insufficient_data")
        self.assertIn("mensal", result["reason"])


class PanoramaDashboardTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="panorama-owner", email="panorama@example.com", password="StrongPass123!"
        )
        self.profile = PerfilUsuario.objects.create(
            owner=self.user,
            nicho="Eletrônicos",
            meta_retorno_mensal=Decimal("200.00"),
            meta_investimento_mensal=Decimal("100.00"),
        )
        self.today = timezone.localdate()

    def _create_finance_marketplace(self, name="Magalu"):
        from financeiro.models import Marketplace
        return Marketplace.objects.create(user=self.user, name=name)

    def test_home_renders_global_filters_and_panorama_sections(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Filtros globais")
        self.assertContains(response, "Vendas identificadas e cliques registrados")
        self.assertContains(response, "Termômetro financeiro")
        self.assertContains(response, "Lucro líquido consolidado")
        self.assertContains(response, "Produtos coletados")
        self.assertContains(response, "Links criados no período com status atual OK")

    def test_filter_options_are_scoped_to_authenticated_user(self):
        from core.panorama import dashboard_filter_options
        from core.models import Produto

        other = User.objects.create_user(username="other-panorama", password="StrongPass123!")
        Produto.objects.create(owner=self.user, marketplace="Magalu", categoria="Eletrônicos", url_produto="https://example.com/a")
        Produto.objects.create(owner=other, marketplace="Plataforma Exclusiva Outra Conta", categoria="Moda", url_produto="https://example.com/b")
        options = dashboard_filter_options(self.user)
        self.assertIn("Magalu", options["platforms"])
        self.assertIn("Eletrônicos", options["niches"])
        self.assertNotIn("Plataforma Exclusiva Outra Conta", options["platforms"])
        self.assertNotIn("Moda", options["niches"])

    def test_all_history_disables_cpa_last_30_days_default(self):
        from cpa.models import Campaign, PerformanceRecord, Platform
        from core.panorama import build_panorama_context

        platform = Platform.objects.create(user=self.user, name="Magalu", code="magalu")
        campaign = Campaign.objects.create(user=self.user, name="Campanha antiga", platform=platform)
        old_date = self.today - timedelta(days=120)
        PerformanceRecord.objects.create(
            user=self.user, campaign=campaign, date=old_date,
            spend=Decimal("50.00"), clicks=22, conversions=2,
        )
        context = build_panorama_context(self.user, {"all_time": "1"}, self.profile)
        self.assertEqual(context["dashboard_filters"]["start_date"], None)
        self.assertEqual(context["dashboard_filters"]["end_date"], None)
        self.assertEqual(context["cpa_metrics"]["record_count"], 1)
        self.assertEqual(context["metrics_snapshot"]["metrics"]["total_clicks"]["value"], 22)

    def test_chart_keeps_sales_and_clicks_separate(self):
        from cpa.models import Campaign, PerformanceRecord, Platform
        from financeiro.models import Commission
        from core.panorama import build_panorama_context

        finance_marketplace = self._create_finance_marketplace()
        Commission.objects.create(
            user=self.user, marketplace=finance_marketplace,
            amount=Decimal("25.00"), sale_value=Decimal("200.00"),
            order_id="panorama-order-1", commission_date=self.today, status="approved",
        )
        ad_platform = Platform.objects.create(user=self.user, name="Magalu", code="magalu")
        campaign = Campaign.objects.create(user=self.user, name="Cliques", platform=ad_platform)
        PerformanceRecord.objects.create(
            user=self.user, campaign=campaign, date=self.today,
            spend=Decimal("10.00"), clicks=17, conversions=1,
        )
        context = build_panorama_context(self.user, {
            "start_date": self.today.isoformat(), "end_date": self.today.isoformat(),
        }, self.profile)
        chart = context["sales_clicks"]
        self.assertEqual(chart["sales_status"], "available")
        self.assertEqual(chart["clicks_status"], "available")
        self.assertEqual(chart["data"][1][1], 1)
        self.assertEqual(chart["data"][1][2], 17)
        self.assertIn("não atribuídos", chart["clicks_reason"])

    def test_niche_filter_does_not_show_unclassified_financial_records_as_complete(self):
        from cpa.models import Campaign, PerformanceRecord
        from financeiro.models import Commission, Expense
        from core.panorama import build_panorama_context

        marketplace = self._create_finance_marketplace()
        Commission.objects.create(
            user=self.user, marketplace=marketplace, amount=Decimal("35.00"),
            sale_value=Decimal("180.00"), order_id="niche-order-1",
            commission_date=self.today, status="approved",
        )
        Expense.objects.create(
            user=self.user, description="Custo sem produto", amount=Decimal("20.00"), date=self.today,
        )
        campaign = Campaign.objects.create(user=self.user, name="CPA sem nicho")
        PerformanceRecord.objects.create(
            user=self.user, campaign=campaign, date=self.today,
            spend=Decimal("10.00"), clicks=9, conversions=1,
        )
        context = build_panorama_context(self.user, {
            "start_date": self.today.isoformat(),
            "end_date": self.today.isoformat(),
            "niche": "Eletrônicos",
        }, self.profile)
        metrics = context["metrics_snapshot"]["metrics"]
        self.assertEqual(metrics["total_clicks"]["status"], "insufficient_data")
        self.assertEqual(metrics["net_profit_roi"]["status"], "insufficient_data")
        self.assertEqual(metrics["gross_revenue"]["status"], "insufficient_data")
        self.assertEqual(context["sales_clicks"]["clicks_status"], "insufficient_data")
        self.assertEqual(context["financial_thermometer"]["status"], "insufficient_data")
        self.assertEqual(context["best_profitable_product"]["status"], "insufficient_data")

    def test_best_product_requires_explicit_product_links_and_exact_catalog_url(self):
        from core.models import Produto
        from financeiro.models import Commission, Expense, Product
        from core.panorama import build_panorama_context

        marketplace = self._create_finance_marketplace()
        url = "https://shop.example.com/product/sku-01"
        finance_product = Product.objects.create(
            user=self.user, marketplace=marketplace, name="Produto com identidade", url=url, category="Eletrônicos",
        )
        catalog = Produto.objects.create(
            owner=self.user, marketplace="Magalu", categoria="Eletrônicos", nome="Produto Catálogo",
            url_produto=url, preco_atual=Decimal("299.90"), imagem_url="https://img.example.com/p.png",
        )
        Commission.objects.create(
            user=self.user, marketplace=marketplace, product=finance_product,
            amount=Decimal("100.00"), sale_value=Decimal("299.90"), order_id="rank-order-1",
            commission_date=self.today, status="approved",
        )
        Expense.objects.create(
            user=self.user, marketplace=marketplace, product=finance_product,
            description="Custo produto", amount=Decimal("25.00"), date=self.today,
        )
        context = build_panorama_context(self.user, {"all_time": "1"}, self.profile)
        best = context["best_profitable_product"]
        self.assertEqual(best["status"], "available")
        self.assertEqual(best["product"]["profit"], Decimal("75.00"))
        self.assertEqual(best["product"]["image_url"], catalog.imagem_url)
        self.assertEqual(best["product"]["current_price"], catalog.preco_atual)
        self.assertIsNone(best["product"]["conversion_rate"])


    def test_catalog_products_and_active_links_use_their_own_period_dates(self):
        from core.models import Afiliado, Produto
        from core.panorama import build_panorama_context

        product = Produto.objects.create(
            owner=self.user, marketplace="Magalu", categoria="Eletrônicos",
            nome="Produto antigo", url_produto="https://example.com/old-product",
        )
        Afiliado.objects.create(
            produto=product, status="OK", link_afiliado="https://example.com/affiliate",
        )
        old_date = self.today - timedelta(days=120)
        Produto.objects.filter(pk=product.pk).update(criado_em=timezone.make_aware(datetime.combine(old_date, time.min)))

        context = build_panorama_context(self.user, {
            "start_date": self.today.isoformat(), "end_date": self.today.isoformat(),
            "platform": "Magalu", "niche": "Eletrônicos",
        }, self.profile)
        self.assertEqual(context["products"], 0)
        self.assertEqual(context["links"], 1)

    def test_filter_validation_rejects_foreign_platform_and_invalid_date(self):
        from core.panorama import parse_dashboard_filters
        from financeiro.models import Marketplace

        other = User.objects.create_user(username="other-filters", password="StrongPass123!")
        Marketplace.objects.create(user=other, name="Plataforma privada")
        filters = parse_dashboard_filters({"platform": "Plataforma privada", "start_date": "2026-99-99"}, self.user)
        self.assertEqual(filters["platform"], "Plataforma privada")
        self.assertTrue(filters["errors"])
        self.assertEqual(filters["start_date"], self.today.replace(day=1))
