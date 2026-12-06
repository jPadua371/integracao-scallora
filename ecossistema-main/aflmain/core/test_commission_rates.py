import json
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from .desktop_api import _token_for
from .models import Produto, TaxaComissaoCategoria
from .recommendations import commission_rate_with_source

User = get_user_model()


class CommissionSourceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="ana@example.com", email="ana@example.com", password="x")

    def _produto(self, **kw):
        data = {"owner": self.user, "nome": "Fritadeira Air Fryer 4L", "marketplace": "MAGALU",
                "categoria": "cozinha", "preco_atual": Decimal("300.00"), "url_produto": f"https://x/{Produto.objects.count()}"}
        data.update(kw)
        return Produto.objects.create(**data)

    def test_magalu_without_data_is_marked_as_estimate(self):
        taxa, origem = commission_rate_with_source(self._produto())
        self.assertEqual(origem, "estimada")
        # Air fryer em "cozinha" é eletroportátil: estimativa conservadora, não 6,5%.
        self.assertEqual(taxa, Decimal("4.00"))

    def test_magalu_electronics_estimate_is_conservative(self):
        taxa, _ = commission_rate_with_source(self._produto(nome="Smartphone Samsung", categoria="celulares"))
        self.assertEqual(taxa, Decimal("2.00"))

    def test_user_category_rate_wins_over_estimate(self):
        TaxaComissaoCategoria.objects.create(owner=self.user, marketplace="MAGALU", categoria="Cozinha",
                                             categoria_chave="cozinha", taxa=Decimal("3.50"))
        self.assertEqual(commission_rate_with_source(self._produto()), (Decimal("3.50"), "categoria"))

    def test_value_read_from_partner_badge_is_marketplace_source(self):
        # Selo do Parceiro Magalu: R$ 8,34 num produto de R$ 99,00.
        produto = self._produto(preco_atual=Decimal("99.00"), comissao_valor=Decimal("8.34"))
        self.assertEqual(commission_rate_with_source(produto), (Decimal("8.42"), "marketplace"))

    def test_user_product_rate_wins_over_badge_value(self):
        produto = self._produto(comissao_valor=Decimal("8.34"), comissao_porcentagem=Decimal("5.00"))
        self.assertEqual(commission_rate_with_source(produto), (Decimal("5.00"), "produto"))

    def test_product_rate_wins_over_category_rate(self):
        TaxaComissaoCategoria.objects.create(owner=self.user, marketplace="MAGALU", categoria="Cozinha",
                                             categoria_chave="cozinha", taxa=Decimal("3.50"))
        produto = self._produto(comissao_porcentagem=Decimal("5.00"))
        self.assertEqual(commission_rate_with_source(produto), (Decimal("5.00"), "produto"))


class CommissionRatesApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="ana@example.com", email="ana@example.com", password="x")
        self.auth = {"HTTP_AUTHORIZATION": f"Bearer {_token_for(self.user)}"}
        self.produto = Produto.objects.create(
            owner=self.user, nome="Fritadeira Air Fryer", marketplace="MAGALU", categoria="Cozinha",
            preco_atual=Decimal("300.00"), url_produto="https://x/1", imagem_url="https://img/1.jpg",
        )

    def _put(self, url, payload):
        return self.client.put(url, data=json.dumps(payload), content_type="application/json", **self.auth)

    def test_hot_products_expose_commission_source(self):
        res = self.client.get("/api/desktop/hot-products/", **self.auth).json()
        item = res["produtos"][0]
        self.assertEqual(item["commissionSource"], "estimada")
        self.assertIn("Estimativa", item["commissionNote"])

    def test_save_category_rate_updates_hot_products(self):
        lista = self.client.get("/api/desktop/commission-rates/", **self.auth).json()["categorias"]
        self.assertEqual(lista[0]["categoria"], "Cozinha")
        self.assertEqual(lista[0]["estimada"], 4.0)
        self.assertIsNone(lista[0]["taxa"])

        res = self._put("/api/desktop/commission-rates/", {"taxas": [{"marketplace": "MAGALU", "categoria": "Cozinha", "taxa": "3,5"}]})
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(res.json()["categorias"][0]["taxa"], 3.5)

        item = self.client.get("/api/desktop/hot-products/", **self.auth).json()["produtos"][0]
        self.assertEqual(item["commissionSource"], "categoria")
        self.assertEqual(item["commissionRate"], 3.5)
        self.assertEqual(item["commissionPerSale"], 10.5)

        # taxa vazia remove a linha e volta para a estimativa
        self._put("/api/desktop/commission-rates/", {"taxas": [{"marketplace": "MAGALU", "categoria": "Cozinha", "taxa": None}]})
        self.assertFalse(TaxaComissaoCategoria.objects.exists())

    def test_rejects_unrealistic_rate(self):
        res = self._put("/api/desktop/commission-rates/", {"taxas": [{"marketplace": "MAGALU", "categoria": "Cozinha", "taxa": 80}]})
        self.assertEqual(res.status_code, 400)

    def test_product_commission_override(self):
        res = self._put(f"/api/desktop/hot-products/{self.produto.pk}/commission/", {"taxa": 5})
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(res.json()["produto"]["commissionSource"], "produto")
        self._put(f"/api/desktop/hot-products/{self.produto.pk}/commission/", {"taxa": None})
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.comissao_porcentagem, Decimal("0.00"))

    def test_other_users_product_is_not_found(self):
        outro = User.objects.create_user(username="b@example.com", password="x")
        alheio = Produto.objects.create(owner=outro, nome="X", marketplace="MAGALU", url_produto="https://x/2")
        res = self._put(f"/api/desktop/hot-products/{alheio.pk}/commission/", {"taxa": 5})
        self.assertEqual(res.status_code, 404)
