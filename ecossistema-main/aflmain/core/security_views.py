from __future__ import annotations

import base64
import hashlib
import io
from datetime import timedelta

import qrcode
from django.contrib import messages
from django.contrib.auth import get_user_model, login as auth_login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .models import (
    AccountRecoveryToken,
    AccountSecuritySettings,
    SecurityEvent,
    TrustedDevice,
)
from .security import (
    PENDING_LOGIN_SECONDS,
    TOTP_SETUP_MINUTES,
    TRUSTED_DEVICE_DAYS,
    clear_login_failures,
    consume_totp_code,
    consume_unlock_recovery_token,
    create_trusted_device,
    decrypt_totp_secret,
    encrypt_totp_secret,
    generate_totp_secret,
    login_is_locked,
    provisioning_uri,
    record_login_failure,
    record_security_event,
    send_unlock_recovery_email,
    totp_is_enabled,
    user_has_active_lock,
)

User = get_user_model()
TRUSTED_DEVICE_COOKIE = "scallora_trusted_device"
PENDING_SESSION_KEYS = (
    "pending_2fa_user_id",
    "pending_2fa_next",
    "pending_2fa_remember_me",
    "pending_2fa_created_at",
)


def _clear_pending_login(request):
    for key in PENDING_SESSION_KEYS:
        request.session.pop(key, None)


def _pending_login_user(request):
    user_id = request.session.get("pending_2fa_user_id")
    created_at = request.session.get("pending_2fa_created_at")
    if not user_id or not created_at:
        return None
    try:
        age = timezone.now().timestamp() - float(created_at)
    except (TypeError, ValueError):
        age = PENDING_LOGIN_SECONDS + 1
    if age < 0 or age > PENDING_LOGIN_SECONDS:
        _clear_pending_login(request)
        return None
    return User.objects.filter(pk=user_id, is_active=True).first()


def _recovery_email_after_lock(user, request):
    if user is not None:
        send_unlock_recovery_email(user, request)


@never_cache
def login_two_factor(request):
    user = _pending_login_user(request)
    if user is None or not totp_is_enabled(user):
        _clear_pending_login(request)
        messages.error(request, "A verificação em duas etapas expirou. Entre novamente.")
        return redirect("login")

    locked, locked_until = login_is_locked(user)
    if locked:
        _clear_pending_login(request)
        messages.error(
            request,
            "Acesso temporariamente bloqueado. Caso o envio de e-mail esteja configurado, consulte as instruções no endereço cadastrado; o bloqueio termina em 10 minutos.",
        )
        return redirect("login")

    error = ""
    if request.method == "POST":
        code = request.POST.get("totp_code", "")
        counter = consume_totp_code(user, code)
        if counter is None:
            record_security_event(user, "TOTP_FAILED")
            just_locked, _ = record_login_failure(user)
            if just_locked or user_has_active_lock(user):
                _recovery_email_after_lock(user, request)
                _clear_pending_login(request)
                messages.error(
                    request,
                    "Acesso bloqueado por 10 minutos. Se o envio de e-mail estiver configurado, as instruções serão encaminhadas ao endereço cadastrado.",
                )
                return redirect("login")
            error = "Código inválido, expirado ou já utilizado. Confira o autenticador e tente novamente."
        else:
            remember_me = bool(request.session.get("pending_2fa_remember_me"))
            destination = request.session.get("pending_2fa_next") or "/home/"
            trust_device = request.POST.get("trust_device") == "on"
            _clear_pending_login(request)
            auth_login(request, user)
            request.session.set_expiry(60 * 60 * 24 * 14 if remember_me else 0)
            clear_login_failures(user)
            record_security_event(user, "LOGIN_SUCCEEDED")
            response = redirect(destination)
            if trust_device:
                _, raw_token = create_trusted_device(
                    user,
                    device_type="BROWSER",
                    label=(request.POST.get("device_label") or "Navegador confiável").strip()[:120],
                    user_agent=request.META.get("HTTP_USER_AGENT", ""),
                    lifetime_days=TRUSTED_DEVICE_DAYS,
                )
                response.set_cookie(
                    TRUSTED_DEVICE_COOKIE,
                    raw_token,
                    max_age=TRUSTED_DEVICE_DAYS * 24 * 60 * 60,
                    httponly=True,
                    secure=request.is_secure(),
                    samesite="Lax",
                    path="/",
                )
            response["Cache-Control"] = "no-store, private"
            return response

    response = render(request, "core/login_two_factor.html", {"error": error})
    response["Cache-Control"] = "no-store, private"
    return response


@login_required
@never_cache
def security_settings(request):
    security, _ = AccountSecuritySettings.objects.get_or_create(owner=request.user)
    pending_secret = ""
    qr_data_uri = ""
    configuration_error = ""
    pending_valid = bool(
        security.totp_secret_encrypted
        and not security.totp_enabled
        and security.totp_pending_expires_at
        and security.totp_pending_expires_at > timezone.now()
    )
    if pending_valid:
        try:
            pending_secret = decrypt_totp_secret(security.totp_secret_encrypted)
            uri = provisioning_uri(pending_secret, request.user.email or request.user.get_username())
            qr = qrcode.make(uri)
            buffer = io.BytesIO()
            qr.save(buffer, format="PNG")
            qr_data_uri = "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")
        except (ImproperlyConfigured, ValueError) as exc:
            configuration_error = str(exc)

    devices = TrustedDevice.objects.filter(owner=request.user).order_by("-created_at")[:50]
    events = SecurityEvent.objects.filter(owner=request.user).order_by("-created_at")[:20]
    response = render(request, "core/seguranca.html", {
        "security": security,
        "pending_valid": pending_valid,
        "pending_secret": pending_secret,
        "qr_data_uri": qr_data_uri,
        "configuration_error": configuration_error,
        "devices": devices,
        "events": events,
        "now": timezone.now(),
    })
    response["Cache-Control"] = "no-store, private"
    return response


@login_required
@require_POST
@never_cache
def start_totp_setup(request):
    if not request.user.check_password(request.POST.get("current_password", "")):
        messages.error(request, "Confirme sua senha atual para iniciar a configuração do autenticador.")
        return redirect("security_settings")

    security, _ = AccountSecuritySettings.objects.get_or_create(owner=request.user)
    if security.totp_enabled:
        messages.info(request, "A autenticação em duas etapas já está ativada.")
        return redirect("security_settings")

    try:
        secret = generate_totp_secret()
        encrypted = encrypt_totp_secret(secret)
    except (ImproperlyConfigured, ValueError) as exc:
        messages.error(request, str(exc))
        return redirect("security_settings")

    security.totp_secret_encrypted = encrypted
    security.totp_pending_expires_at = timezone.now() + timedelta(minutes=TOTP_SETUP_MINUTES)
    security.totp_last_counter = None
    security.save(update_fields=["totp_secret_encrypted", "totp_pending_expires_at", "totp_last_counter", "updated_at"])
    record_security_event(request.user, "TOTP_SETUP_STARTED")
    messages.success(request, "Leia o QR Code no aplicativo autenticador e confirme um código válido para ativar o 2FA.")
    return redirect("security_settings")


@login_required
@require_POST
@never_cache
def confirm_totp_setup(request):
    counter = consume_totp_code(request.user, request.POST.get("totp_code", ""), pending=True)
    if counter is None:
        record_security_event(request.user, "TOTP_FAILED")
        messages.error(request, "Código inválido ou configuração expirada. Gere um novo segredo e tente novamente.")
        return redirect("security_settings")

    record_security_event(request.user, "TOTP_ENABLED")
    messages.success(request, "Autenticação em duas etapas ativada. Novos dispositivos precisarão do código do autenticador.")
    return redirect("security_settings")


@login_required
@require_POST
@never_cache
def disable_totp(request):
    if not request.user.check_password(request.POST.get("current_password", "")):
        messages.error(request, "Senha atual incorreta. O 2FA continua ativado.")
        return redirect("security_settings")

    counter = consume_totp_code(request.user, request.POST.get("totp_code", ""))
    if counter is None:
        record_security_event(request.user, "TOTP_FAILED")
        messages.error(request, "Código do autenticador inválido, expirado ou já utilizado. O 2FA continua ativado.")
        return redirect("security_settings")

    with transaction.atomic():
        security = AccountSecuritySettings.objects.select_for_update().get(owner=request.user)
        security.totp_enabled = False
        security.totp_secret_encrypted = ""
        security.totp_pending_expires_at = None
        security.totp_last_counter = None
        security.security_version += 1
        security.save(update_fields=[
            "totp_enabled", "totp_secret_encrypted", "totp_pending_expires_at",
            "totp_last_counter", "security_version", "updated_at",
        ])
        TrustedDevice.objects.filter(owner=request.user, revoked_at__isnull=True).update(revoked_at=timezone.now())
    record_security_event(request.user, "TOTP_DISABLED")
    messages.success(request, "Autenticação em duas etapas desativada e dispositivos confiáveis revogados.")
    response = redirect("security_settings")
    response.delete_cookie(TRUSTED_DEVICE_COOKIE, path="/", samesite="Lax")
    return response


@login_required
@require_POST
def revoke_trusted_device(request, device_id: int):
    device = get_object_or_404(TrustedDevice, pk=device_id, owner=request.user)
    if device.revoked_at is None:
        device.revoked_at = timezone.now()
        device.save(update_fields=["revoked_at"])
        record_security_event(request.user, "DEVICE_REVOKED")
    response = redirect("security_settings")
    raw_cookie = request.COOKIES.get(TRUSTED_DEVICE_COOKIE, "")
    current_hash = hashlib.sha256(raw_cookie.encode("utf-8")).hexdigest() if raw_cookie else ""
    if raw_cookie and constant_time_compare(current_hash, device.token_hash):
        response.delete_cookie(TRUSTED_DEVICE_COOKIE, path="/", samesite="Lax")
    messages.success(request, "Dispositivo revogado. Ele precisará passar novamente pela verificação em duas etapas.")
    return response


@never_cache
def request_login_recovery(request):
    if request.method == "POST":
        identifier = (request.POST.get("email") or "").strip()
        user = User.objects.filter(email__iexact=identifier, is_active=True).order_by("pk").first()
        if user is None:
            user = User.objects.filter(username__iexact=identifier, is_active=True).order_by("pk").first()
        if user and user_has_active_lock(user):
            send_unlock_recovery_email(user, request)
        # Resposta idêntica para contas inexistentes, não bloqueadas ou sem e-mail.
        messages.success(
            request,
            "Se houver uma conta bloqueada com esse endereço e o envio de e-mail estiver configurado, as instruções serão encaminhadas.",
        )
        return redirect("security_recovery_request")
    response = render(request, "core/login_recovery_request.html")
    response["Cache-Control"] = "no-store, private"
    return response


def _recovery_user(uidb64):
    try:
        user_id = force_str(urlsafe_base64_decode(uidb64))
    except (TypeError, ValueError, UnicodeDecodeError):
        raise Http404
    return get_object_or_404(User, pk=user_id, is_active=True)


@never_cache
def confirm_login_recovery(request, uidb64: str, token: str):
    user = _recovery_user(uidb64)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    valid = AccountRecoveryToken.objects.filter(
        owner=user,
        purpose="UNLOCK",
        token_hash=token_hash,
        consumed_at__isnull=True,
        expires_at__gt=timezone.now(),
    ).exists()
    if not valid:
        messages.error(request, "Este link é inválido, expirou ou já foi utilizado. Solicite uma nova liberação.")
        return redirect("security_recovery_request")

    if request.method == "POST":
        if consume_unlock_recovery_token(user, token):
            messages.success(
                request,
                "Bloqueio removido. Entre com sua senha e, quando solicitado, o código do autenticador.",
            )
            return redirect("login")
        messages.error(request, "Este link é inválido, expirou ou já foi utilizado.")
        return redirect("security_recovery_request")

    response = render(request, "core/login_recovery_confirm.html")
    response["Cache-Control"] = "no-store, private"
    response["Referrer-Policy"] = "no-referrer"
    return response
