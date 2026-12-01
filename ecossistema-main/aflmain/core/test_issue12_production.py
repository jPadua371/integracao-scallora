from django.contrib.auth import get_user_model
from django.test import TestCase

from core.models import PerfilUsuario


User = get_user_model()


class Issue12ThemePreferenceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="issue12-theme", password="SenhaSegura123!")

    def test_theme_endpoint_requires_authentication(self):
        response = self.client.post("/perfil/tema/", {"theme": "dark"})
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])

    def test_theme_preference_is_persisted_for_the_authenticated_user(self):
        self.client.force_login(self.user)
        response = self.client.post("/perfil/tema/", {"theme": "dark"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"ok": True, "theme": "dark"})
        self.assertEqual(PerfilUsuario.objects.get(owner=self.user).theme_preference, "dark")

    def test_invalid_theme_is_rejected_without_overwriting_preference(self):
        self.client.force_login(self.user)
        profile, _ = PerfilUsuario.objects.get_or_create(owner=self.user)
        profile.theme_preference = "light"
        profile.save(update_fields=["theme_preference", "atualizado_em"])
        response = self.client.post("/perfil/tema/", {"theme": "blue"})
        self.assertEqual(response.status_code, 400)
        profile.refresh_from_db()
        self.assertEqual(profile.theme_preference, "light")


class Issue12HealthCheckTests(TestCase):
    def test_health_check_returns_database_status_without_exposing_details(self):
        response = self.client.get("/healthz/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "database": "ok"})


class Issue12RequestCorrelationTests(TestCase):
    def test_health_response_contains_request_correlation_id(self):
        response = self.client.get("/healthz/")
        self.assertTrue(response.get("X-Request-ID"))
        self.assertEqual(len(response["X-Request-ID"]), 32)


class Issue12SecretLogScrubbingTests(TestCase):
    def test_sensitive_values_are_removed_from_structured_log_message(self):
        import logging
        from core.middleware import SecretScrubbingJsonFormatter

        record = logging.LogRecord(
            "scallora.test", logging.INFO, __file__, 1,
            "Authorization: Bearer bearer-token-secret app_secret=meta-secret client_secret=ml-secret GET /oauth/callback?code=oauth-code&state=oauth-state",
            (), None,
        )
        rendered = SecretScrubbingJsonFormatter().format(record)
        self.assertNotIn("bearer-token-secret", rendered)
        self.assertNotIn("meta-secret", rendered)
        self.assertNotIn("ml-secret", rendered)
        self.assertNotIn("oauth-code", rendered)
        self.assertNotIn("oauth-state", rendered)
        self.assertIn("[REDACTED]", rendered)
