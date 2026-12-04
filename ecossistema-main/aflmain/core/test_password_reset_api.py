import json
from urllib.parse import parse_qs, urlparse

from django.contrib.auth import get_user_model
from django.core import mail
from unittest import mock

from django.test import TestCase, override_settings

from .desktop_api import _token_for
from .models import SecurityEvent

User = get_user_model()


def post(client, url, payload=None, **headers):
    return client.post(url, data=json.dumps(payload or {}), content_type="application/json", **headers)


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    FRONTEND_URL="https://app.scallora.test",
)
class PasswordResetApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="ana@example.com", email="ana@example.com",
            password="SenhaAntiga#2026", first_name="Ana",
        )

    def _request_link(self, email="ana@example.com"):
        res = post(self.client, "/api/desktop/password-reset/", {"email": email})
        self.assertEqual(res.status_code, 200)
        return res

    def _link_params(self):
        body = mail.outbox[-1].body
        url = next(line for line in body.splitlines() if line.startswith("https://"))
        parsed = urlparse(url)
        self.assertEqual(parsed.path, "/redefinir-senha")
        qs = parse_qs(parsed.query)
        return qs["uid"][0], qs["token"][0]

    def test_request_sends_email_with_frontend_link(self):
        self._request_link("ANA@example.com ")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["ana@example.com"])
        self.assertTrue(mail.outbox[0].body.count("https://app.scallora.test/redefinir-senha?"))

    def test_unknown_email_is_reported(self):
        res = post(self.client, "/api/desktop/password-reset/", {"email": "ninguem@example.com"})
        self.assertEqual(res.status_code, 404)
        self.assertEqual(res.json()["codigo"], "email_not_found")
        self.assertIn("email", res.json()["campos"])
        self.assertEqual(len(mail.outbox), 0)

    def test_email_has_html_version_with_button(self):
        self._request_link()
        html, mimetype = mail.outbox[0].alternatives[0]
        self.assertEqual(mimetype, "text/html")
        self.assertIn("Criar nova senha", html)
        self.assertIn("https://app.scallora.test/redefinir-senha?", html)

    @override_settings(FRONTEND_URL="", ALLOWED_HOSTS=["scallora.com.br", "testserver"])
    def test_link_uses_same_origin_on_vercel(self):
        post(self.client, "/api/desktop/password-reset/", {"email": "ana@example.com"},
             HTTP_HOST="scallora.com.br", HTTP_ORIGIN="https://scallora.com.br")
        self.assertIn("https://scallora.com.br/redefinir-senha?", mail.outbox[0].body)

    @override_settings(FRONTEND_URL="", ALLOWED_HOSTS=["scallora.com.br", "testserver"])
    def test_foreign_origin_is_ignored(self):
        with mock.patch.dict("os.environ", {"VERCEL_PROJECT_PRODUCTION_URL": "scallora.com.br"}):
            post(self.client, "/api/desktop/password-reset/", {"email": "ana@example.com"},
                 HTTP_HOST="scallora.com.br", HTTP_ORIGIN="https://site-malicioso.com")
        self.assertIn("https://scallora.com.br/redefinir-senha?", mail.outbox[0].body)
        self.assertNotIn("malicioso", mail.outbox[0].body)

    def test_invalid_email_is_rejected(self):
        res = post(self.client, "/api/desktop/password-reset/", {"email": "ana@"})
        self.assertEqual(res.status_code, 400)
        self.assertIn("email", res.json()["campos"])

    def test_resend_is_throttled(self):
        self._request_link()
        res = post(self.client, "/api/desktop/password-reset/", {"email": "ana@example.com"})
        self.assertEqual(res.status_code, 429)
        self.assertEqual(len(mail.outbox), 1)

    def test_send_failure_is_reported_and_allows_retry(self):
        with mock.patch("django.core.mail.EmailMultiAlternatives.send", side_effect=OSError("smtp down")):
            res = post(self.client, "/api/desktop/password-reset/", {"email": "ana@example.com"})
        self.assertEqual(res.status_code, 502)
        self.assertEqual(res.json()["codigo"], "send_failed")
        self._request_link()
        self.assertEqual(len(mail.outbox), 1)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend", DEBUG=False)
    def test_production_without_smtp_says_so(self):
        res = post(self.client, "/api/desktop/password-reset/", {"email": "ana@example.com"})
        self.assertEqual(res.status_code, 503)
        self.assertEqual(res.json()["codigo"], "email_not_configured")

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend", DEBUG=True)
    def test_debug_console_returns_dev_link(self):
        with mock.patch("sys.stdout"):
            res = post(self.client, "/api/desktop/password-reset/", {"email": "ana@example.com"})
        self.assertEqual(res.status_code, 200)
        self.assertIn("/redefinir-senha?", res.json()["dev_link"])

    def test_confirm_changes_password_and_invalidates_link_and_old_tokens(self):
        old_token = _token_for(self.user)
        self._request_link()
        uid, token = self._link_params()

        self.assertEqual(post(self.client, "/api/desktop/password-reset/validate/", {"uid": uid, "token": token}).status_code, 200)

        res = post(self.client, "/api/desktop/password-reset/confirm/", {
            "uid": uid, "token": token, "password": "NovaSenha#2026", "password_confirm": "NovaSenha#2026",
        })
        self.assertEqual(res.status_code, 200, res.content)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("NovaSenha#2026"))
        self.assertTrue(SecurityEvent.objects.filter(owner=self.user, event_type="PASSWORD_RESET_COMPLETED").exists())

        # Link de uso único
        again = post(self.client, "/api/desktop/password-reset/confirm/", {
            "uid": uid, "token": token, "password": "OutraSenha#2026",
        })
        self.assertEqual(again.status_code, 400)
        self.assertEqual(again.json()["codigo"], "invalid_token")

        # Token Bearer anterior deixa de valer
        me = self.client.get("/api/desktop/me/", HTTP_AUTHORIZATION=f"Bearer {old_token}")
        self.assertEqual(me.status_code, 401)

        # Login com a nova senha funciona
        login = post(self.client, "/api/desktop/login/", {"username": "ana@example.com", "password": "NovaSenha#2026"})
        self.assertEqual(login.status_code, 200)

    def test_confirm_rejects_weak_or_mismatched_password(self):
        self._request_link()
        uid, token = self._link_params()
        weak = post(self.client, "/api/desktop/password-reset/confirm/", {"uid": uid, "token": token, "password": "123"})
        self.assertEqual(weak.status_code, 400)
        self.assertIn("password", weak.json()["campos"])
        mismatch = post(self.client, "/api/desktop/password-reset/confirm/", {
            "uid": uid, "token": token, "password": "NovaSenha#2026", "password_confirm": "Outra#2026x",
        })
        self.assertEqual(mismatch.status_code, 400)
        self.assertIn("password_confirm", mismatch.json()["campos"])
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("SenhaAntiga#2026"))

    def test_tampered_link_is_rejected(self):
        res = post(self.client, "/api/desktop/password-reset/validate/", {"uid": "xx", "token": "abc"})
        self.assertEqual(res.status_code, 400)


class EmailCheckApiTests(TestCase):
    def setUp(self):
        User.objects.create_user(username="ana@example.com", email="ana@example.com", password="SenhaAntiga#2026")

    def test_taken_email(self):
        res = post(self.client, "/api/desktop/email-check/", {"email": "ANA@example.com"}).json()
        self.assertFalse(res["valido"])
        self.assertEqual(res["codigo"], "email_taken")

    def test_free_email(self):
        res = post(self.client, "/api/desktop/email-check/", {"email": "nova@example.com"}).json()
        self.assertTrue(res["valido"])

    def test_disposable_email(self):
        res = post(self.client, "/api/desktop/email-check/", {"email": "x@mailinator.com"}).json()
        self.assertEqual(res["codigo"], "domain_invalid")

    @override_settings(EMAIL_DOMAIN_CHECK=True)
    def test_missing_domain(self):
        with mock.patch("core.email_check._domain_resolves", return_value=False):
            res = post(self.client, "/api/desktop/email-check/", {"email": "x@gmail.con"}).json()
        self.assertEqual(res["codigo"], "domain_invalid")

    @override_settings(EMAIL_DOMAIN_CHECK=True)
    def test_dns_unavailable_accepts(self):
        with mock.patch("core.email_check._domain_resolves", return_value=None):
            res = post(self.client, "/api/desktop/email-check/", {"email": "x@empresa-desconhecida.com.br"}).json()
        self.assertTrue(res["valido"])

    @override_settings(EMAIL_DOMAIN_CHECK=True)
    def test_register_rejects_missing_domain(self):
        with mock.patch("core.email_check._domain_resolves", return_value=False):
            res = post(self.client, "/api/desktop/register/", {
                "nome": "Bia", "email": "bia@hotmial.co", "password": "SenhaForte#2026x",
            })
        self.assertEqual(res.status_code, 400)
        self.assertIn("email", res.json()["campos"])


@override_settings(PUBLIC_RATE_LIMITS=True)
class PublicRateLimitTests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    def test_register_is_limited_per_ip(self):
        codes = [
            post(self.client, "/api/desktop/register/", {"nome": "X", "email": "x", "password": "1"}).status_code
            for _ in range(11)
        ]
        self.assertEqual(codes[:10], [400] * 10)
        self.assertEqual(codes[10], 429)

    def test_limit_is_per_ip(self):
        for _ in range(10):
            post(self.client, "/api/desktop/register/", {}, HTTP_X_REAL_IP="1.1.1.1")
        self.assertEqual(post(self.client, "/api/desktop/register/", {}, HTTP_X_REAL_IP="1.1.1.1").status_code, 429)
        self.assertEqual(post(self.client, "/api/desktop/register/", {}, HTTP_X_REAL_IP="2.2.2.2").status_code, 400)
