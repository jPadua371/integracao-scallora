import json
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from .desktop_api import _token_for
from .models import Afiliado, PerfilUsuario, Produto, TemplateOferta

User = get_user_model()


def post(client, url, payload=None, token=None):
    headers = {"HTTP_AUTHORIZATION": f"Bearer {token}"} if token else {}
    return client.post(url, data=json.dumps(payload or {}), content_type="application/json", **headers)


class FrontendRegisterTests(TestCase):
    def test_register_creates_user_profile_and_returns_working_token(self):
        res = post(self.client, "/api/desktop/register/", {
            "nome": "Ana Teste",
            "email": "Ana@Example.com",
            "telefone": "(11) 99999-0000",
            "nicho": "Casa e Cozinha",
            "password": "SenhaForte#2026x",
            "timezone": "America/Sao_Paulo",
        })
        self.assertEqual(res.status_code, 201, res.content)
        user = User.objects.get(email="ana@example.com")
        profile = PerfilUsuario.objects.get(owner=user)
        self.assertFalse(profile.onboarding_completed)
        self.assertEqual(profile.telefone, "(11) 99999-0000")
        self.assertEqual(profile.nicho, "Casa e Cozinha")
        me = self.client.get("/api/desktop/me/", HTTP_AUTHORIZATION=f"Bearer {res.json()['token']}")
        self.assertEqual(me.status_code, 200)
        usuario = me.json()["usuario"]
        self.assertEqual(usuario["nome"], "Ana Teste")
        self.assertEqual(usuario["email"], "ana@example.com")
        self.assertEqual(usuario["telefone"], "(11) 99999-0000")
        self.assertEqual(usuario["nicho"], "Casa e Cozinha")

    def test_register_rejects_duplicate_email_and_weak_password(self):
        User.objects.create_user(username="dup@example.com", email="dup@example.com", password="SenhaForte#2026x")
        dup = post(self.client, "/api/desktop/register/", {"nome": "X", "email": "dup@example.com", "password": "SenhaForte#2026x"})
        self.assertEqual(dup.status_code, 400)
        weak = post(self.client, "/api/desktop/register/", {"nome": "X", "email": "new@example.com", "password": "123"})
        self.assertEqual(weak.status_code, 400)
        self.assertFalse(User.objects.filter(email="new@example.com").exists())


class FrontendHotProductsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="a@example.com", email="a@example.com", password="SenhaForte#2026x")
        self.other = User.objects.create_user(username="b@example.com", email="b@example.com", password="SenhaForte#2026x")
        self.token = _token_for(self.user)
        self.produto = Produto.objects.create(
            owner=self.user, marketplace="MAGALU", categoria="cozinha", nome="Air Fryer",
            url_produto="https://example.com/p1", preco_anterior=Decimal("300.00"), preco_atual=Decimal("200.00"),
            comissao_porcentagem=Decimal("8.00"),
        )
        Afiliado.objects.create(produto=self.produto, link_afiliado="https://aff.example/p1", status="OK")
        Produto.objects.create(owner=self.other, marketplace="MAGALU", categoria="sala", nome="Alheio", url_produto="https://example.com/x")

    def test_requires_token(self):
        self.assertEqual(self.client.get("/api/desktop/hot-products/").status_code, 401)
        self.assertEqual(post(self.client, "/api/desktop/hot-products/refresh/").status_code, 401)

    def test_returns_only_own_products_in_front_shape(self):
        res = self.client.get("/api/desktop/hot-products/", HTTP_AUTHORIZATION=f"Bearer {self.token}")
        self.assertEqual(res.status_code, 200)
        items = res.json()["produtos"]
        self.assertIsInstance(items, list)
        names = [i["name"] for i in items]
        self.assertNotIn("Alheio", names)
        for item in items:
            for key in ("id", "name", "category", "marketplaceName", "currentPrice", "previousPrice",
                        "discountPercent", "affiliateUrl", "commissionRate", "salesCount30d", "updatedAt"):
                self.assertIn(key, item)
            self.assertIsNone(item["salesCount30d"])  # sem dado de vendas não vira zero

    def test_refresh_recomputes(self):
        res = post(self.client, "/api/desktop/hot-products/refresh/", token=self.token)
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["sucesso"])


class FrontendCategoriesTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="a@example.com", email="a@example.com", password="SenhaForte#2026x")
        self.token = _token_for(self.user)

    def test_create_and_list_custom_category(self):
        created = post(self.client, "/api/desktop/categories/", {"chave": "Air Fryer", "chamadas": ["Oferta!"]}, self.token)
        self.assertEqual(created.status_code, 201, created.content)
        listed = self.client.get("/api/desktop/categories/", HTTP_AUTHORIZATION=f"Bearer {self.token}").json()
        self.assertEqual([c["id"] for c in listed["personalizadas"]], [created.json()["id"]])
        self.assertTrue(TemplateOferta.objects.filter(owner=self.user, tipo="KEYWORD").exists())

    def test_requires_template_or_flag_and_auth(self):
        self.assertEqual(post(self.client, "/api/desktop/categories/", {"chave": "x"}, self.token).status_code, 400)
        self.assertEqual(post(self.client, "/api/desktop/categories/", {"chave": "x", "chamadas": ["a"]}).status_code, 401)


class FrontendCatalogTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="a@example.com", email="a@example.com", password="SenhaForte#2026x")
        self.other = User.objects.create_user(username="b@example.com", email="b@example.com", password="SenhaForte#2026x")
        self.token = _token_for(self.user)
        self.auth = {"HTTP_AUTHORIZATION": f"Bearer {self.token}"}

    def create(self, **extra):
        payload = {"name": "Fone", "platform": "magalu", "original_url": "https://example.com/fone", **extra}
        return post(self.client, "/api/desktop/catalog/", payload, self.token)

    def test_crud_and_stats_flow(self):
        created = self.create(price=99.9, affiliate_link="https://aff.example/fone", category="audio")
        self.assertEqual(created.status_code, 201, created.content)
        body = created.json()
        self.assertEqual((body["platform"], body["status"], body["price"]), ("magalu", "active", 99.9))
        pid = body["id"]

        pending = self.create(name="Sem link", original_url="https://example.com/sem-link")
        self.assertEqual(pending.json()["status"], "pending_link")

        stats = self.client.get("/api/desktop/catalog/stats/", **self.auth).json()
        self.assertEqual((stats["total_products"], stats["active_products"], stats["missing_affiliate_links"]), (2, 1, 1))

        listed = self.client.get("/api/desktop/catalog/?status=pending_link&ordering=name", **self.auth).json()
        self.assertEqual([r["name"] for r in listed["results"]], ["Sem link"])
        searched = self.client.get("/api/desktop/catalog/?search=fone&platform=magalu", **self.auth).json()
        self.assertEqual(searched["count"], 1)

        patched = self.client.patch(f"/api/desktop/catalog/{pid}/", data=json.dumps({"name": "Fone 2", "affiliate_link": ""}),
                                    content_type="application/json", **self.auth)
        self.assertEqual(patched.status_code, 200, patched.content)
        self.assertEqual((patched.json()["name"], patched.json()["status"]), ("Fone 2", "pending_link"))

        self.assertEqual(self.client.delete(f"/api/desktop/catalog/{pid}/", **self.auth).status_code, 200)
        self.assertEqual(self.client.get("/api/desktop/catalog/", **self.auth).json()["count"], 1)

    def test_validation_and_duplicates(self):
        self.assertEqual(post(self.client, "/api/desktop/catalog/", {"name": "", "platform": "magalu"}, self.token).status_code, 400)
        self.assertEqual(post(self.client, "/api/desktop/catalog/", {"name": "X", "platform": "magalu"}, self.token).status_code, 400)
        self.assertEqual(self.create(original_url="not a url").status_code, 400)
        self.assertEqual(self.create().status_code, 201)
        self.assertEqual(self.create().status_code, 409)

    def test_isolated_between_users_and_requires_token(self):
        pid = self.create().json()["id"]
        other = {"HTTP_AUTHORIZATION": f"Bearer {_token_for(self.other)}"}
        self.assertEqual(self.client.get("/api/desktop/catalog/", **other).json()["count"], 0)
        self.assertEqual(self.client.delete(f"/api/desktop/catalog/{pid}/", **other).status_code, 404)
        self.assertEqual(self.client.get("/api/desktop/catalog/").status_code, 401)

    def test_sync_returns_count(self):
        self.create()
        res = post(self.client, "/api/desktop/catalog/sync/", token=self.token)
        self.assertEqual((res.status_code, res.json()["synced_count"]), (200, 1))


from django.test import override_settings  # noqa: E402


class ApiCorsTests(TestCase):
    def _client_with(self, origins):
        from core.middleware import ApiCorsMiddleware
        from django.http import JsonResponse
        from django.test import RequestFactory
        with override_settings(CORS_ALLOWED_ORIGINS=origins):
            mw = ApiCorsMiddleware(lambda r: JsonResponse({"ok": True}))
        return mw, RequestFactory()

    def test_allowed_origin_gets_headers_and_preflight_succeeds(self):
        mw, rf = self._client_with(["https://app.example.com"])
        res = mw(rf.options("/api/desktop/hot-products/", HTTP_ORIGIN="https://app.example.com"))
        self.assertEqual(res.status_code, 204)
        self.assertEqual(res["Access-Control-Allow-Origin"], "https://app.example.com")
        self.assertIn("Authorization", res["Access-Control-Allow-Headers"])

    def test_other_origin_or_path_gets_nothing(self):
        mw, rf = self._client_with(["https://app.example.com"])
        self.assertNotIn("Access-Control-Allow-Origin", mw(rf.get("/api/desktop/me/", HTTP_ORIGIN="https://evil.example")))
        self.assertNotIn("Access-Control-Allow-Origin", mw(rf.get("/home/", HTTP_ORIGIN="https://app.example.com")))
