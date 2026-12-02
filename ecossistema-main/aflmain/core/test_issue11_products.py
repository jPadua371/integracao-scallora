import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from core.models import Afiliado, Execucao, PerfilUsuario, Produto, ProdutoQuente
from integrations.services.amazon_catalog import extract_amazon_asin
from core.recommendations import (
    ALGORITHM_VERSION,
    estimate_commission_per_sale,
    score_personalized_product,
    atualizar_produtos_quentes,
)

User = get_user_model()


class RecommendationServiceTests(TestCase):
    def test_amazon_asin_extraction_requires_supported_product_path(self):
        self.assertEqual(extract_amazon_asin("https://www.amazon.com.br/dp/B012345678"), "B012345678")
        self.assertEqual(extract_amazon_asin("https://www.amazon.com.br/gp/product/b012345678"), "B012345678")
        self.assertIsNone(extract_amazon_asin("https://www.amazon.com.br/s?k=organizador"))
        self.assertIsNone(extract_amazon_asin("https://example.com/dp/B012345678"))
        self.assertIsNone(extract_amazon_asin("https://amazon.com/dp/B012345678"))
        self.assertIsNone(extract_amazon_asin("javascript:alert(1)"))

    def setUp(self):
        self.owner = User.objects.create_user(username="recommend-owner", password="SafePassword123!")
        self.other = User.objects.create_user(username="recommend-other", password="SafePassword123!")
        self.profile = PerfilUsuario.objects.create(
            owner=self.owner,
            nicho="Casa e decoração",
            plataformas_divulgacao=["MAGALU"],
            meta_investimento_mensal="1000.00",
            meta_retorno_mensal="2500.00",
        )

    def product(self, **overrides):
        values = {
            "owner": self.owner,
            "marketplace": "MAGALU",
            "categoria": "Casa e decoracao",
            "nome": "Organizador",
            "url_produto": "https://example.com/organizador",
            "preco_anterior": "150.00",
            "preco_atual": "100.00",
            "comissao_porcentagem": "10.00",
        }
        values.update(overrides)
        return Produto.objects.create(**values)

    def test_commission_per_sale_is_estimated_only_with_price_and_rate(self):
        product = self.product()
        amount, source = estimate_commission_per_sale(product)
        self.assertEqual(str(amount), "10.00")
        self.assertIn("estimativa", source)

        product.preco_atual = None
        product.comissao_porcentagem = 0
        product.comissao_valor = 0
        amount, _ = estimate_commission_per_sale(product)
        self.assertIsNone(amount)

    def test_personalized_score_explains_niche_platform_and_goals(self):
        product = self.product()
        _, _, score, reason = score_personalized_product(product, self.profile)
        self.assertGreater(score, 5)
        self.assertIn("nicho", reason)
        self.assertIn("plataformas preferidas", reason)
        self.assertIn("meta mensal de retorno", reason)
        self.assertIn("meta de investimento", reason)

    def test_recommendation_uses_owned_active_affiliate_portfolio_as_context(self):
        product = self.product(
            categoria="Sala de estar", marketplace="MERCADO_LIVRE",
            url_produto="https://example.com/portfolio-candidate",
        )
        _, _, _score, reason = score_personalized_product(
            product,
            None,
            portfolio=[("Sala de estar", "MERCADO_LIVRE")],
        )
        self.assertIn("categoria também aparece em produtos com afiliação ativa", reason)
        self.assertIn("marketplace também aparece no seu portfólio afiliado", reason)

    def test_recommendations_include_owned_products_and_exclude_other_users(self):
        self.product(url_produto="https://example.com/recommended")
        already_affiliated = self.product(url_produto="https://example.com/affiliated")
        Afiliado.objects.create(
            produto=already_affiliated,
            status="OK",
            link_afiliado="https://affiliate.example.com/track/1",
        )
        link_pending = self.product(url_produto="https://example.com/link-pending")
        Afiliado.objects.create(
            produto=link_pending,
            status="REVISAR",
            link_afiliado="https://affiliate.example.com/pending/2",
        )
        Produto.objects.create(
            owner=self.other,
            marketplace="MAGALU",
            categoria="Casa",
            nome="Produto de outra conta",
            url_produto="https://example.com/other-owner",
        )

        self.assertTrue(atualizar_produtos_quentes(self.owner, forcar=True))
        recommended_ids = set(ProdutoQuente.objects.filter(owner=self.owner).values_list("produto_id", flat=True))
        expected_ids = set(Produto.objects.filter(owner=self.owner).values_list("pk", flat=True))
        self.assertEqual(recommended_ids, expected_ids)
        self.assertFalse(ProdutoQuente.objects.filter(produto__owner=self.other).exists())

    def test_profile_change_invalidates_recommendation_cache(self):
        product = self.product(url_produto="https://example.com/cache")
        atualizar_produtos_quentes(self.owner, forcar=True)
        first = ProdutoQuente.objects.get(owner=self.owner, produto=product)
        first_signature = first.assinatura_contexto
        self.profile.nicho = "Informática"
        self.profile.plataformas_divulgacao = ["AMAZON"]
        self.profile.save()

        refreshed = atualizar_produtos_quentes(self.owner, forcar=False)
        self.assertTrue(refreshed)
        second = ProdutoQuente.objects.get(owner=self.owner, produto=product)
        self.assertNotEqual(second.assinatura_contexto, first_signature)
        self.assertEqual(second.versao_algoritmo, ALGORITHM_VERSION)

    def test_pending_affiliate_link_invalidates_cache(self):
        product = self.product(url_produto="https://example.com/pending-cache")
        atualizar_produtos_quentes(self.owner, forcar=True)
        first = ProdutoQuente.objects.get(owner=self.owner, produto=product)
        first_signature = first.assinatura_contexto
        Afiliado.objects.create(
            produto=product, status="REVISAR", link_afiliado="https://affiliate.example/pending"
        )
        refreshed = atualizar_produtos_quentes(self.owner, forcar=False)
        self.assertTrue(refreshed)
        second = ProdutoQuente.objects.get(owner=self.owner, produto=product)
        self.assertNotEqual(second.assinatura_contexto, first_signature)
        self.assertTrue(ProdutoQuente.objects.filter(owner=self.owner, produto=product).exists())

    def test_price_history_change_invalidates_cache(self):
        from core.models import HistoricoPreco
        product = self.product(url_produto="https://example.com/history-cache")
        atualizar_produtos_quentes(self.owner, forcar=True)
        first = ProdutoQuente.objects.get(owner=self.owner, produto=product)
        first_signature = first.assinatura_contexto
        HistoricoPreco.objects.create(produto=product, preco="130.00")
        HistoricoPreco.objects.create(produto=product, preco="110.00")
        refreshed = atualizar_produtos_quentes(self.owner, forcar=False)
        second = ProdutoQuente.objects.get(owner=self.owner, produto=product)
        self.assertTrue(refreshed)
        self.assertNotEqual(second.assinatura_contexto, first_signature)
        self.assertIn("histórico registrado indica queda de preço", second.motivo)


class ProductCatalogViewTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="catalog-owner", password="SafePassword123!")
        self.other = User.objects.create_user(username="catalog-other", password="SafePassword123!")
        self.client.force_login(self.owner)

    def test_products_page_shows_owned_catalog_and_not_other_users_products(self):
        product = Produto.objects.create(
            owner=self.owner,
            marketplace="MAGALU",
            categoria="Casa",
            nome="Meu produto",
            descricao="Descrição informada pela origem",
            url_produto="https://example.com/my-product",
        )
        Produto.objects.create(
            owner=self.other,
            marketplace="AMAZON",
            categoria="Casa",
            nome="Produto alheio",
            url_produto="https://example.com/other-product",
        )
        response = self.client.get(reverse("produtos_quentes"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Meu produto")
        self.assertContains(response, "Descrição informada pela origem")
        self.assertNotContains(response, "Produto alheio")
        self.assertEqual(response.context["catalogo_total"], 1)
        self.assertEqual(response.context["catalogo_produtos"][0].pk, product.pk)

    def test_products_page_does_not_offer_automatic_affiliation_without_asin(self):
        Produto.objects.create(
            owner=self.owner, marketplace="AMAZON", categoria="Casa",
            nome="Busca genérica Amazon", url_produto="https://www.amazon.com.br/s?k=organizador",
        )
        response = self.client.get(reverse("produtos_quentes"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "URL sem ASIN identificável")
        self.assertNotContains(response, "Gerar link Amazon")

    def test_products_page_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse("produtos_quentes"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_missing_sales_are_displayed_as_missing_not_zero(self):
        product = Produto.objects.create(
            owner=self.owner, marketplace="SHOPEE", categoria="Casa",
            nome="Produto sem vendas conhecidas", url_produto="https://example.com/no-sales",
        )
        response = self.client.get(reverse("produtos_quentes"))
        self.assertIsNone(product.vendas_count)
        self.assertContains(response, "Sem dado de vendas")

    def test_catalog_is_paginated_without_losing_total_count(self):
        for index in range(26):
            Produto.objects.create(
                owner=self.owner, marketplace="MAGALU", categoria="Casa",
                nome=f"Produto {index:02d}", url_produto=f"https://example.com/p-{index}",
            )
        response = self.client.get(reverse("produtos_quentes"), {"pagina_catalogo": "2"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["catalogo_total"], 26)
        self.assertEqual(response.context["catalogo_filtrado_total"], 26)
        self.assertEqual(len(response.context["catalogo_produtos"]), 2)
        self.assertEqual(response.context["catalogo_pagina"].number, 2)


class DesktopCatalogMetadataTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="catalog-api", password="SafePassword123!")
        self.execution = Execucao.objects.create(owner=self.user, estado="EXECUTANDO")
        login = self.client.post(
            "/api/desktop/login/",
            data=json.dumps({"username": "catalog-api", "password": "SafePassword123!"}),
            content_type="application/json",
        )
        self.assertEqual(login.status_code, 200)
        self.client.defaults["HTTP_AUTHORIZATION"] = f"Bearer {login.json()['token']}"

    def test_desktop_ingest_preserves_description_and_explicit_zero_sales(self):
        response = self.client.post(
            "/api/desktop/products/ingest/",
            data=json.dumps({
                "execution_id": self.execution.pk,
                "marketplace": "MERCADO_LIVRE",
                "nome": "Mesa compacta",
                "descricao": "Descrição enviada pela coleta desktop.",
                "categoria": "Móveis",
                "url_produto": "https://www.mercadolivre.com.br/p/MLB555",
                "vendas_count": 0,
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        product = Produto.objects.get(owner=self.user, url_produto="https://www.mercadolivre.com.br/p/MLB555")
        self.assertEqual(product.descricao, "Descrição enviada pela coleta desktop.")
        self.assertEqual(product.vendas_count, 0)
        self.assertEqual(response.json()["produto"]["vendas_count"], 0)

    def test_desktop_ingest_does_not_turn_missing_sales_into_zero(self):
        response = self.client.post(
            "/api/desktop/products/ingest/",
            data=json.dumps({
                "execution_id": self.execution.pk,
                "marketplace": "MERCADO_LIVRE",
                "nome": "Produto sem métrica",
                "categoria": "Móveis",
                "url_produto": "https://www.mercadolivre.com.br/p/MLB556",
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        product = Produto.objects.get(owner=self.user, url_produto="https://www.mercadolivre.com.br/p/MLB556")
        self.assertIsNone(product.vendas_count)
