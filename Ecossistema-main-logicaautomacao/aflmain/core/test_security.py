import base64
import hashlib
import json
import re
from datetime import timedelta

from cryptography.fernet import Fernet
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import (
    AccountRecoveryToken,
    AccountSecuritySettings,
    LoginThrottle,
    SecurityEvent,
    TrustedDevice,
)
from .security import (
    create_trusted_device,
    decrypt_totp_secret,
    encrypt_totp_secret,
    generate_totp,
    generate_totp_secret,
    provisioning_uri,
    trusted_device_for_token,
    verify_totp,
)

User = get_user_model()
TEST_TOTP_KEY = Fernet.generate_key().decode("ascii")


class TOTPPrimitiveTests(TestCase):
    def test_rfc6238_sha1_vector_at_59_seconds(self):
        # RFC 6238 Appendix B, SHA-1, truncado para os seis dígitos do app.
        secret = base64.b32encode(b"12345678901234567890").decode("ascii").rstrip("=")
        code = generate_totp(secret, at_time=59)
        self.assertEqual(code, "287082")
        self.assertEqual(verify_totp(secret, code, at_time=59), 1)

    def test_replayed_counter_is_rejected(self):
        secret = generate_totp_secret()
        code = generate_totp(secret, at_time=59)
        self.assertIsNone(verify_totp(secret, code, at_time=59, last_counter=1))

    def test_invalid_and_expired_codes_are_rejected(self):
        secret = generate_totp_secret()
        self.assertIsNone(verify_totp(secret, "12ab56", at_time=59))
        code = generate_totp(secret, at_time=59)
        self.assertIsNone(verify_totp(secret, code, at_time=180, window=0))

    def test_provisioning_uri_is_standard_otpauth_totp(self):
        uri = provisioning_uri("JBSWY3DPEHPK3PXP", "pessoa@example.com")
        self.assertTrue(uri.startswith("otpauth://totp/"))
        self.assertIn("issuer=Scallora", uri)
        self.assertIn("algorithm=SHA1", uri)
        self.assertIn("digits=6", uri)
        self.assertIn("period=30", uri)


@override_settings(
    TOTP_ENCRYPTION_KEY=TEST_TOTP_KEY,
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    DEFAULT_FROM_EMAIL="Scallora <no-reply@example.test>",
)
class AccountSecurityTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="security@example.test",
            email="security@example.test",
            password="SenhaSegura123!",
        )
        self.secret = generate_totp_secret()
        self.security = AccountSecuritySettings.objects.create(
            owner=self.user,
            totp_secret_encrypted=encrypt_totp_secret(self.secret),
            totp_enabled=True,
        )

    def login_payload(self, **overrides):
        data = {"username": self.user.email, "password": "SenhaSegura123!"}
        data.update(overrides)
        return data

    def test_totp_secret_is_encrypted_at_rest(self):
        self.security.refresh_from_db()
        self.assertNotEqual(self.security.totp_secret_encrypted, self.secret)
        self.assertEqual(decrypt_totp_secret(self.security.totp_secret_encrypted), self.secret)

    def test_first_login_on_new_browser_requires_totp_before_authentication(self):
        response = self.client.post(reverse("login"), self.login_payload())
        self.assertRedirects(response, reverse("login_two_factor"))
        self.assertNotIn("_auth_user_id", self.client.session)

        response = self.client.post(reverse("login_two_factor"), {"totp_code": generate_totp(self.secret)})
        self.assertRedirects(response, "/home/")
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.pk)

    def test_browser_can_be_trusted_and_skip_the_next_totp_challenge(self):
        self.client.post(reverse("login"), self.login_payload())
        response = self.client.post(reverse("login_two_factor"), {
            "totp_code": generate_totp(self.secret),
            "trust_device": "on",
            "device_label": "Notebook pessoal",
        })
        self.assertEqual(response.status_code, 302)
        self.assertIn("scallora_trusted_device", response.cookies)
        device = TrustedDevice.objects.get(owner=self.user, device_type="BROWSER")
        self.assertEqual(device.label, "Notebook pessoal")

        self.client.cookies.pop(settings.SESSION_COOKIE_NAME, None)
        response = self.client.post(reverse("login"), self.login_payload())
        self.assertRedirects(response, "/home/")
        self.assertNotIn("pending_2fa_user_id", self.client.session)

    def test_revoking_browser_device_requires_totp_again(self):
        self.client.post(reverse("login"), self.login_payload())
        self.client.post(reverse("login_two_factor"), {
            "totp_code": generate_totp(self.secret),
            "trust_device": "on",
        })
        device = TrustedDevice.objects.get(owner=self.user, device_type="BROWSER")
        self.client.post(reverse("security_device_revoke", args=[device.pk]))
        device.refresh_from_db()
        self.assertIsNotNone(device.revoked_at)

        self.client.logout()
        response = self.client.post(reverse("login"), self.login_payload())
        self.assertRedirects(response, reverse("login_two_factor"))

    def test_expired_trusted_device_is_not_accepted(self):
        device, raw_token = create_trusted_device(
            self.user, device_type="BROWSER", label="Notebook", lifetime_days=1
        )
        self.assertEqual(trusted_device_for_token(self.user, raw_token), device)
        TrustedDevice.objects.filter(pk=device.pk).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        self.assertIsNone(trusted_device_for_token(self.user, raw_token))

    def test_five_invalid_totp_codes_lock_login_and_request_recovery(self):
        self.client.post(reverse("login"), self.login_payload())
        for _ in range(5):
            response = self.client.post(
                reverse("login_two_factor"), {"totp_code": "invalid"}
            )
        self.assertRedirects(response, reverse("login"))
        throttle = LoginThrottle.objects.get(owner=self.user)
        self.assertEqual(throttle.failed_attempts, 5)
        self.assertGreater(throttle.locked_until, timezone.now())
        self.assertEqual(len(mail.outbox), 1)

    def test_setup_requires_password_then_valid_totp_confirmation(self):
        # Conta de teste começa sem 2FA para exercitar o onboarding.
        self.security.totp_enabled = False
        self.security.totp_secret_encrypted = ""
        self.security.save(update_fields=["totp_enabled", "totp_secret_encrypted"])
        self.client.force_login(self.user)

        response = self.client.post(reverse("security_totp_start"), {"current_password": "incorreta"})
        self.assertRedirects(response, reverse("security_settings"))
        self.security.refresh_from_db()
        self.assertFalse(self.security.totp_secret_encrypted)

        self.client.post(reverse("security_totp_start"), {"current_password": "SenhaSegura123!"})
        self.security.refresh_from_db()
        pending_secret = decrypt_totp_secret(self.security.totp_secret_encrypted)
        self.assertFalse(self.security.totp_enabled)
        self.assertIsNotNone(self.security.totp_pending_expires_at)
        self.assertNotEqual(self.security.totp_secret_encrypted, pending_secret)

        response = self.client.get(reverse("security_settings"))
        self.assertContains(response, "data:image/png;base64,")
        self.assertContains(response, pending_secret)

        self.client.post(reverse("security_totp_confirm"), {"totp_code": "invalid"})
        self.security.refresh_from_db()
        self.assertFalse(self.security.totp_enabled)

        response = self.client.post(reverse("security_totp_confirm"), {"totp_code": generate_totp(pending_secret)})
        self.assertRedirects(response, reverse("security_settings"))
        self.security.refresh_from_db()
        self.assertTrue(self.security.totp_enabled)
        self.assertIsNone(self.security.totp_pending_expires_at)

    def test_fifth_wrong_password_locks_shared_account_and_sends_recovery_email(self):
        for _ in range(5):
            response = self.client.post(reverse("login"), self.login_payload(password="SenhaErrada123!"))
        self.assertEqual(response.status_code, 200)
        throttle = LoginThrottle.objects.get(owner=self.user)
        self.assertEqual(throttle.failed_attempts, 5)
        self.assertGreater(throttle.locked_until, timezone.now())
        self.assertEqual(len(mail.outbox), 1)
        self.assertNotIn("SenhaErrada123!", mail.outbox[0].body)

        # A segunda instância/cliente enxerga o mesmo bloqueio persistido no banco.
        second_client = Client()
        response = second_client.post(reverse("login"), self.login_payload())
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", second_client.session)
        self.assertContains(response, "temporariamente bloqueado")

    def test_recovery_token_is_hashed_one_time_and_does_not_authenticate(self):
        for _ in range(5):
            self.client.post(reverse("login"), self.login_payload(password="SenhaErrada123!"))
        body = mail.outbox[0].body
        match = re.search(r"/login/recuperar/([^/]+)/([^/]+)/", body)
        self.assertIsNotNone(match)
        uidb64, raw_token = match.groups()
        token = AccountRecoveryToken.objects.get(owner=self.user)
        self.assertEqual(token.token_hash, hashlib.sha256(raw_token.encode("utf-8")).hexdigest())
        self.assertNotEqual(token.token_hash, raw_token)

        recovery_url = reverse("security_recovery_confirm", args=[uidb64, raw_token])
        response = self.client.post(recovery_url)
        self.assertRedirects(response, reverse("login"))
        self.assertNotIn("_auth_user_id", self.client.session)
        token.refresh_from_db()
        self.assertIsNotNone(token.consumed_at)

        # O mesmo link não pode ser reutilizado.
        response = self.client.get(recovery_url)
        self.assertRedirects(response, reverse("security_recovery_request"))

        # A liberação remove apenas o lock; senha correta ainda inicia o desafio TOTP.
        response = self.client.post(reverse("login"), self.login_payload())
        self.assertRedirects(response, reverse("login_two_factor"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_expired_recovery_token_is_rejected(self):
        for _ in range(5):
            self.client.post(reverse("login"), self.login_payload(password="SenhaErrada123!"))
        match = re.search(r"/login/recuperar/([^/]+)/([^/]+)/", mail.outbox[0].body)
        uidb64, raw_token = match.groups()
        token = AccountRecoveryToken.objects.get(owner=self.user)
        token.expires_at = timezone.now() - timedelta(seconds=1)
        token.save(update_fields=["expires_at"])
        response = self.client.post(reverse("security_recovery_confirm", args=[uidb64, raw_token]))
        self.assertRedirects(response, reverse("security_recovery_request"))
        self.assertIsNotNone(LoginThrottle.objects.get(owner=self.user).locked_until)

    def test_user_cannot_revoke_another_accounts_device(self):
        device, _ = create_trusted_device(self.user, device_type="BROWSER", label="Meu navegador")
        other = User.objects.create_user(username="other@example.test", password="OutraSenha123!")
        client = Client()
        client.force_login(other)
        response = client.post(reverse("security_device_revoke", args=[device.pk]))
        self.assertEqual(response.status_code, 404)
        device.refresh_from_db()
        self.assertIsNone(device.revoked_at)

    def test_security_events_never_have_secret_or_code_fields(self):
        event = SecurityEvent.objects.create(owner=self.user, event_type="TOTP_FAILED")
        self.assertEqual(set(field.name for field in event._meta.fields), {"id", "owner", "event_type", "created_at"})


@override_settings(TOTP_ENCRYPTION_KEY=TEST_TOTP_KEY)
class DesktopTwoFactorTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="desktop-2fa@example.test",
            email="desktop-2fa@example.test",
            password="SenhaDesktop123!",
        )
        self.secret = generate_totp_secret()
        AccountSecuritySettings.objects.create(
            owner=self.user,
            totp_secret_encrypted=encrypt_totp_secret(self.secret),
            totp_enabled=True,
        )

    def test_desktop_api_requires_totp_and_binds_token_to_revocable_device(self):
        payload = {"username": self.user.email, "password": "SenhaDesktop123!"}
        response = self.client.post("/api/desktop/login/", data=json.dumps(payload), content_type="application/json")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["codigo"], "two_factor_required")

        payload["totp_code"] = generate_totp(self.secret)
        response = self.client.post("/api/desktop/login/", data=json.dumps(payload), content_type="application/json")
        self.assertEqual(response.status_code, 200)
        token = response.json()["token"]
        device = TrustedDevice.objects.get(owner=self.user, device_type="DESKTOP")

        self.client.defaults["HTTP_AUTHORIZATION"] = f"Bearer {token}"
        self.assertEqual(self.client.get("/api/desktop/me/").status_code, 200)

        web_client = Client()
        web_client.force_login(self.user)
        web_client.post(reverse("security_device_revoke", args=[device.pk]))
        self.assertEqual(self.client.get("/api/desktop/me/").status_code, 401)
