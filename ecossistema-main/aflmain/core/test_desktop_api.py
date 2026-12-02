import json
from django.contrib.auth import get_user_model
from django.test import TestCase

from .models import Produto, Execucao, DataProvenance, DataRelationship


class DesktopApiTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username="desktop_tester", password="Senha-forte-123")
        self.other = User.objects.create_user(username="other_tester", password="Senha-forte-456")

    def _token(self, username="desktop_tester", password="Senha-forte-123"):
        response = self.client.post(
            "/api/desktop/login/",
            data=json.dumps({"username": username, "password": password}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        return response.json()["token"]

    def _auth(self, token):
        self.client.defaults["HTTP_AUTHORIZATION"] = f"Bearer {token}"

    def test_login_and_me(self):
        self._auth(self._token())
        response = self.client.get("/api/desktop/me/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["usuario"]["username"], "desktop_tester")

    def test_patch_me_updates_profile_fields(self):
        self._auth(self._token())
        response = self.client.patch(
            "/api/desktop/me/",
            data=json.dumps({"nome": "Tester Atualizado", "telefone": "11988887777", "nicho": "Tech"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        usuario = response.json()["usuario"]
        self.assertEqual(usuario["nome"], "Tester Atualizado")
        self.assertEqual(usuario["telefone"], "11988887777")
        self.assertEqual(usuario["nicho"], "Tech")

    def test_invalid_login_is_rejected(self):
        response = self.client.post(
            "/api/desktop/login/",
            data=json.dumps({"username": "desktop_tester", "password": "errada"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 401)

    def test_products_are_isolated_by_owner(self):
        Produto.objects.create(owner=self.user, marketplace="MERCADO_LIVRE", categoria="Busca", nome="Meu produto", url_produto="https://www.mercadolivre.com.br/p/MLB111")
        Produto.objects.create(owner=self.other, marketplace="MERCADO_LIVRE", categoria="Busca", nome="Produto alheio", url_produto="https://www.mercadolivre.com.br/p/MLB222")
        self._auth(self._token())
        response = self.client.get("/api/desktop/products/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([p["nome"] for p in response.json()["produtos"]], ["Meu produto"])

    def test_ingest_requires_owned_execution(self):
        execution = Execucao.objects.create(owner=self.other, estado="EXECUTANDO")
        self._auth(self._token())
        response = self.client.post(
            "/api/desktop/products/ingest/",
            data=json.dumps({
                "execution_id": execution.pk,
                "marketplace": "MERCADO_LIVRE",
                "nome": "Produto",
                "url_produto": "https://www.mercadolivre.com.br/p/MLB333",
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(Produto.objects.count(), 0)

    def test_desktop_product_ingest_records_provenance_and_affiliate_relation(self):
        execution = Execucao.objects.create(owner=self.user, estado="EXECUTANDO")
        self._auth(self._token())
        response = self.client.post(
            "/api/desktop/products/ingest/",
            data=json.dumps({
                "execution_id": execution.pk,
                "marketplace": "MERCADO_LIVRE",
                "nome": "Produto desktop",
                "url_produto": "https://www.mercadolivre.com.br/p/MLB444",
                "link_afiliado": "https://meli.la/affiliate-444",
                "categoria": "Busca desktop",
            }),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        product = Produto.objects.get(owner=self.user, url_produto="https://www.mercadolivre.com.br/p/MLB444")
        self.assertTrue(DataProvenance.objects.filter(
            user=self.user, source_system="desktop_catalog_ingest",
            content_type__model="produto", object_id=product.pk,
        ).exists())
        self.assertTrue(DataProvenance.objects.filter(
            user=self.user, source_system="affiliate_link_capture",
            content_type__model="afiliado", object_id=product.afiliado.pk,
        ).exists())
        self.assertTrue(DataRelationship.objects.filter(
            user=self.user, relationship_type="product_link",
            source_object_id=product.pk, target_object_id=product.afiliado.pk,
        ).exists())

    def test_unauthenticated_data_request_is_rejected(self):
        response = self.client.get("/api/desktop/dashboard/")
        self.assertEqual(response.status_code, 401)

    def test_frontend_metrics_returns_user_scoped_snapshot_and_thermometer(self):
        from decimal import Decimal
        from django.utils import timezone
        from financeiro.models import Commission, Expense, Marketplace

        market = Marketplace.objects.create(user=self.user, name="Magalu")
        today = timezone.localdate()
        Commission.objects.create(
            user=self.user, marketplace=market, amount=Decimal("300.00"),
            sale_value=Decimal("1000.00"), order_id="api-metric-1",
            commission_date=today, status="approved",
        )
        Expense.objects.create(user=self.user, description="Anuncio", amount=Decimal("100.00"), date=today)

        other_market = Marketplace.objects.create(user=self.other, name="Amazon")
        Commission.objects.create(
            user=self.other, marketplace=other_market, amount=Decimal("999.00"),
            order_id="other-api-metric", commission_date=today, status="approved",
        )

        self._auth(self._token())
        response = self.client.get("/api/desktop/metrics/?range=month")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload["sucesso"])
        self.assertEqual(payload["metrics"]["net_profit_roi"]["status"], "available")
        self.assertEqual(payload["metrics"]["net_profit_roi"]["value"], 200.0)
        self.assertEqual(payload["financial_thermometer"]["status"], "available")
        self.assertEqual(payload["financial_thermometer"]["returned"], 300.0)
        self.assertEqual(payload["financial_thermometer"]["cost"], 100.0)

    def test_frontend_integrations_lists_only_owned_connections(self):
        from integrations.models import MarketplaceConnection

        MarketplaceConnection.objects.create(user=self.user, provider="amazon", status="connected", account_label="Minha Amazon")
        MarketplaceConnection.objects.create(user=self.other, provider="magalu", status="connected", account_label="Alheia Magalu")
        self._auth(self._token())
        response = self.client.get("/api/desktop/integrations/")
        self.assertEqual(response.status_code, 200)
        labels = [item["account_label"] for item in response.json()["connections"]]
        self.assertEqual(labels, ["Minha Amazon"])
