"""Serviços de segurança da autenticação central do Scallora.

Inclui TOTP RFC 6238, armazenamento criptografado de segredos, dispositivos
confiáveis, bloqueio persistente e recuperação de bloqueio por e-mail.
Nenhum segredo, código TOTP ou token bruto é gravado em logs ou no banco.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import secrets
import struct
import time
from datetime import timedelta
from urllib.parse import quote

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.mail import send_mail
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from .models import (
    AccountRecoveryToken,
    AccountSecuritySettings,
    LoginThrottle,
    SecurityEvent,
    TrustedDevice,
)

logger = logging.getLogger(__name__)

TRUSTED_DEVICE_COOKIE = "scallora_trusted_device"

TOTP_PERIOD_SECONDS = 30
TOTP_DIGITS = 6
TOTP_WINDOW = 1
LOGIN_MAX_FAILURES = 5
LOGIN_LOCK_MINUTES = 10
RECOVERY_TOKEN_MINUTES = 20
RECOVERY_RESEND_SECONDS = 60
TRUSTED_DEVICE_DAYS = 30
PENDING_LOGIN_SECONDS = 5 * 60
TOTP_SETUP_MINUTES = 10


def _fernet() -> Fernet:
    key = str(getattr(settings, "TOTP_ENCRYPTION_KEY", "") or "").strip()
    if not key or key in {"gere-uma-chave-fernet", "COLE_A_CHAVE_FERNET_AQUI"}:
        raise ImproperlyConfigured(
            "Configure TOTP_ENCRYPTION_KEY com uma chave Fernet exclusiva antes de ativar o TOTP."
        )
    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, UnicodeEncodeError, TypeError) as exc:
        raise ImproperlyConfigured("TOTP_ENCRYPTION_KEY não é uma chave Fernet válida.") from exc


def encrypt_totp_secret(secret: str) -> str:
    if not secret:
        raise ValueError("O segredo TOTP não pode ser vazio.")
    return _fernet().encrypt(secret.encode("ascii")).decode("ascii")


def decrypt_totp_secret(encrypted_secret: str) -> str:
    if not encrypted_secret:
        return ""
    try:
        return _fernet().decrypt(encrypted_secret.encode("ascii")).decode("ascii")
    except (InvalidToken, ValueError, UnicodeEncodeError) as exc:
        raise ImproperlyConfigured(
            "Não foi possível descriptografar o segredo TOTP. Confira a TOTP_ENCRYPTION_KEY configurada."
        ) from exc


def generate_totp_secret() -> str:
    """Gera segredo aleatório de 160 bits codificado em Base32 sem padding."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _secret_bytes(secret: str) -> bytes:
    normalized = (secret or "").strip().replace(" ", "").upper()
    if not normalized:
        raise ValueError("Segredo TOTP vazio.")
    padded = normalized + ("=" * ((8 - len(normalized) % 8) % 8))
    return base64.b32decode(padded, casefold=True)


def generate_totp(secret: str, at_time: float | int | None = None) -> str:
    """Gera um código TOTP SHA-1 de seis dígitos conforme RFC 6238."""
    timestamp = time.time() if at_time is None else float(at_time)
    counter = int(timestamp // TOTP_PERIOD_SECONDS)
    digest = hmac.new(_secret_bytes(secret), struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    binary = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(binary % (10 ** TOTP_DIGITS)).zfill(TOTP_DIGITS)


def verify_totp(
    secret: str,
    code: str,
    *,
    at_time: float | int | None = None,
    last_counter: int | None = None,
    window: int = TOTP_WINDOW,
) -> int | None:
    """Retorna o contador válido; códigos fora da janela ou reutilizados falham."""
    code = str(code or "").strip().replace(" ", "")
    if len(code) != TOTP_DIGITS or not code.isdigit():
        return None
    timestamp = time.time() if at_time is None else float(at_time)
    current_counter = int(timestamp // TOTP_PERIOD_SECONDS)
    for counter in range(current_counter + window, current_counter - window - 1, -1):
        if last_counter is not None and counter <= last_counter:
            continue
        expected = generate_totp(secret, counter * TOTP_PERIOD_SECONDS)
        if hmac.compare_digest(expected, code):
            return counter
    return None


def provisioning_uri(secret: str, account_name: str) -> str:
    issuer = "Scallora"
    label = quote(f"{issuer}:{account_name}", safe="")
    return (
        f"otpauth://totp/{label}?secret={quote(secret)}&issuer={quote(issuer)}"
        f"&algorithm=SHA1&digits={TOTP_DIGITS}&period={TOTP_PERIOD_SECONDS}"
    )


def get_security_settings(user, *, create: bool = False):
    if create:
        settings_obj, _ = AccountSecuritySettings.objects.get_or_create(owner=user)
        return settings_obj
    return AccountSecuritySettings.objects.filter(owner=user).first()


def totp_is_enabled(user) -> bool:
    security = get_security_settings(user)
    return bool(security and security.totp_enabled and security.totp_secret_encrypted)


def security_version_for_user(user) -> int:
    security = get_security_settings(user)
    return security.security_version if security else 0


def _login_key_hash(user, identifier: str) -> str:
    if user is not None:
        value = f"user:{user.pk}"
    else:
        normalized = (identifier or "").strip().casefold()
        value = f"identifier:{normalized}"
    return salted_hmac("core.login.throttle.v1", value, secret=settings.SECRET_KEY).hexdigest()


def login_is_locked(user, identifier: str = "") -> tuple[bool, object | None]:
    key_hash = _login_key_hash(user, identifier)
    bucket = LoginThrottle.objects.filter(key_hash=key_hash).first()
    if not bucket or not bucket.locked_until:
        return False, None
    now = timezone.now()
    if bucket.locked_until > now:
        return True, bucket.locked_until
    # Após os dez minutos, inicia-se uma nova sequência de tentativas.
    LoginThrottle.objects.filter(pk=bucket.pk, locked_until__lte=now).update(
        failed_attempts=0,
        locked_until=None,
    )
    return False, None


def record_login_failure(user, identifier: str = "") -> tuple[bool, object | None]:
    """Incrementa contador no banco compartilhado; o quinto erro inicia lock de 10 min."""
    key_hash = _login_key_hash(user, identifier)
    now = timezone.now()
    with transaction.atomic():
        bucket, _ = LoginThrottle.objects.select_for_update().get_or_create(
            key_hash=key_hash,
            defaults={"owner": user},
        )
        if bucket.locked_until and bucket.locked_until > now:
            return True, bucket.locked_until
        if bucket.locked_until and bucket.locked_until <= now:
            bucket.failed_attempts = 0
            bucket.locked_until = None
        bucket.owner = user
        bucket.failed_attempts += 1
        just_locked = bucket.failed_attempts >= LOGIN_MAX_FAILURES
        if just_locked:
            bucket.locked_until = now + timedelta(minutes=LOGIN_LOCK_MINUTES)
        bucket.save(update_fields=["owner", "failed_attempts", "locked_until", "updated_at"])
        SecurityEvent.objects.create(
            owner=user,
            event_type="LOGIN_LOCKED" if just_locked else "LOGIN_FAILED",
        )
        return just_locked, bucket.locked_until


def clear_login_failures(user, identifier: str = "") -> None:
    LoginThrottle.objects.filter(key_hash=_login_key_hash(user, identifier)).update(
        failed_attempts=0,
        locked_until=None,
    )


def record_security_event(user, event_type: str) -> None:
    # O modelo armazena apenas um código controlado; nunca recebe dados de formulário.
    SecurityEvent.objects.create(owner=user, event_type=event_type)


def consume_totp_code(user, code: str, *, pending: bool = False) -> int | None:
    """Verifica e consome o contador TOTP sob lock transacional (replay prevention)."""
    now = timezone.now()
    with transaction.atomic():
        security = AccountSecuritySettings.objects.select_for_update().filter(owner=user).first()
        if not security or not security.totp_secret_encrypted:
            return None
        if pending:
            if security.totp_enabled or not security.totp_pending_expires_at:
                return None
            if security.totp_pending_expires_at <= now:
                return None
        elif not security.totp_enabled:
            return None
        secret = decrypt_totp_secret(security.totp_secret_encrypted)
        counter = verify_totp(secret, code, at_time=now.timestamp(), last_counter=security.totp_last_counter)
        if counter is None:
            return None
        security.totp_last_counter = counter
        if pending:
            security.totp_enabled = True
            security.totp_pending_expires_at = None
            security.security_version += 1
        security.save(update_fields=[
            "totp_enabled", "totp_pending_expires_at", "totp_last_counter",
            "security_version", "updated_at",
        ])
        return counter


def trusted_device_for_token(user, raw_token: str, *, device_type: str = "BROWSER"):
    if not raw_token:
        return None
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    return TrustedDevice.objects.filter(
        owner=user,
        token_hash=token_hash,
        device_type=device_type,
        revoked_at__isnull=True,
        expires_at__gt=timezone.now(),
    ).first()


def create_trusted_device(
    user,
    *,
    device_type: str = "BROWSER",
    label: str = "Dispositivo confiável",
    user_agent: str = "",
    lifetime_days: int = TRUSTED_DEVICE_DAYS,
) -> tuple[TrustedDevice, str]:
    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    now = timezone.now()
    device = TrustedDevice.objects.create(
        owner=user,
        device_type=device_type,
        label=(label or "Dispositivo confiável")[:120],
        token_hash=token_hash,
        user_agent=(user_agent or "")[:512],
        last_used_at=now,
        expires_at=now + timedelta(days=lifetime_days),
    )
    record_security_event(user, "DEVICE_TRUSTED")
    return device, raw_token


def send_unlock_recovery_email(user, request) -> bool:
    """Envia link com token de uso único; a recuperação só remove o lock."""
    now = timezone.now()
    active_lock = LoginThrottle.objects.filter(owner=user, locked_until__gt=now).exists()
    if not active_lock or not user.email:
        return False
    recent_token = AccountRecoveryToken.objects.filter(
        owner=user,
        purpose="UNLOCK",
        created_at__gte=now - timedelta(seconds=RECOVERY_RESEND_SECONDS),
    ).exists()
    if recent_token:
        return False

    AccountRecoveryToken.objects.filter(owner=user, consumed_at__isnull=True).update(consumed_at=now)
    raw_token = secrets.token_urlsafe(32)
    AccountRecoveryToken.objects.create(
        owner=user,
        purpose="UNLOCK",
        token_hash=hashlib.sha256(raw_token.encode("utf-8")).hexdigest(),
        expires_at=now + timedelta(minutes=RECOVERY_TOKEN_MINUTES),
    )
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    url = request.build_absolute_uri(reverse("security_recovery_confirm", args=[uid, raw_token]))
    subject = "Liberação de acesso — Scallora"
    message = (
        "Recebemos tentativas incorretas de acesso à sua conta e o login foi bloqueado temporariamente.\n\n"
        f"Para liberar o bloqueio, acesse este link (válido por {RECOVERY_TOKEN_MINUTES} minutos e utilizável uma única vez):\n"
        f"{url}\n\n"
        "Este link remove apenas o bloqueio por tentativas. Ele não autentica sua conta nem substitui sua senha "
        "ou o código do aplicativo autenticador. Se você não solicitou esta liberação, ignore esta mensagem."
    )
    try:
        sent = send_mail(
            subject,
            message,
            getattr(settings, "DEFAULT_FROM_EMAIL", "no-reply@localhost"),
            [user.email],
            fail_silently=False,
        )
        record_security_event(user, "RECOVERY_EMAIL_SENT" if sent else "RECOVERY_EMAIL_FAILED")
        return bool(sent)
    except Exception:
        # Não incluir exceção/conteúdo da mensagem no log: o provedor pode ecoar a URL secreta.
        logger.warning("Falha ao enviar e-mail de recuperação de login para a conta %s.", user.pk)
        record_security_event(user, "RECOVERY_EMAIL_FAILED")
        return False


def consume_unlock_recovery_token(user, raw_token: str) -> bool:
    token_hash = hashlib.sha256((raw_token or "").encode("utf-8")).hexdigest()
    now = timezone.now()
    with transaction.atomic():
        token = AccountRecoveryToken.objects.select_for_update().filter(
            owner=user,
            purpose="UNLOCK",
            token_hash=token_hash,
            consumed_at__isnull=True,
            expires_at__gt=now,
        ).first()
        if token is None:
            return False
        token.consumed_at = now
        token.save(update_fields=["consumed_at"])
        AccountRecoveryToken.objects.filter(owner=user, consumed_at__isnull=True).update(consumed_at=now)
        LoginThrottle.objects.filter(owner=user).update(failed_attempts=0, locked_until=None)
        SecurityEvent.objects.create(owner=user, event_type="RECOVERY_COMPLETED")
        return True


def user_has_active_lock(user) -> bool:
    return LoginThrottle.objects.filter(owner=user, locked_until__gt=timezone.now()).exists()
