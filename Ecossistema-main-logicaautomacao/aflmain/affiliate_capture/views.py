from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ImproperlyConfigured, ValidationError
from django.db import transaction
from django.http import JsonResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.template.defaultfilters import slugify
from django.views.decorators.http import require_GET, require_POST

from core.models import ConfiguracaoCanal
from affiliate_capture.models import (
    AffiliateCaptureSettings, AffiliateCategory, AffiliateSource, AffiliateDestination,
    AffiliateReference, AffiliateOfferTemplate, AffiliateRuntimeState,
    AffiliateConversionLog, AffiliateCaptureLog,
)
from affiliate_capture.services.templates import ensure_defaults, validate_template_body
from affiliate_capture.services.keys import product_key
from affiliate_capture.services.link_filter import identify_marketplace, identify_product_link


ACTIVE_STATUSES = {"STARTING", "WAITING_CODE", "WAITING_PASSWORD", "RUNNING", "STOPPING"}


def superuser_required(view_func):
    @login_required
    def wrapped(request, *args, **kwargs):
        if not request.user.is_active or not request.user.is_superuser:
            raise PermissionDenied("A captação de afiliados é exclusiva para superusers.")
        return view_func(request, *args, **kwargs)
    wrapped.__name__ = getattr(view_func, "__name__", "superuser_view")
    wrapped.__doc__ = getattr(view_func, "__doc__")
    return wrapped


def _ensure_owner_data(owner):
    cfg, _ = AffiliateCaptureSettings.objects.get_or_create(owner=owner)
    state, _ = AffiliateRuntimeState.objects.get_or_create(owner=owner)
    ensure_defaults(owner)
    return cfg, state


def _redirect(request, fragment="overview"):
    return redirect(reverse("affiliate_capture:dashboard") + f"#{fragment}")


@superuser_required
@require_GET
def dashboard(request):
    cfg, state = _ensure_owner_data(request.user)
    categories = AffiliateCategory.objects.filter(owner=request.user).prefetch_related("sources", "templates").order_by("is_native", "name")
    destinations = AffiliateDestination.objects.filter(owner=request.user).prefetch_related("categories").order_by("name")
    sources = AffiliateSource.objects.filter(owner=request.user).select_related("category").order_by("category__name", "display_name")
    conversions = AffiliateConversionLog.objects.filter(owner=request.user).select_related("event")[:100]
    logs = AffiliateCaptureLog.objects.filter(owner=request.user)[:150]
    telegram = ConfiguracaoCanal.objects.filter(owner=request.user, canal="TELEGRAM", ativo=True).first()
    context = {
        "cfg": cfg,
        "state": state,
        "categories": categories,
        "destinations": destinations,
        "sources": sources,
        "conversions": conversions,
        "logs": logs,
        "marketplaces": AffiliateReference.MARKETPLACES,
        "references": AffiliateReference.objects.filter(owner=request.user).order_by("-created_at")[:100],
        "telegram_sender_ready": bool(telegram and telegram.token),
        "telegram_phone_saved": bool(cfg.telegram_phone),
        "api_hash_saved": bool(cfg.telegram_api_hash),
        "shopee_secret_saved": bool(cfg.shopee_secret),
    }
    return render(request, "affiliate_capture/dashboard.html", context)


@superuser_required
@require_POST
def save_settings(request):
    cfg, _state = _ensure_owner_data(request.user)
    api_id = request.POST.get("telegram_api_id", "").strip()
    if api_id and not api_id.isdigit():
        messages.error(request, "O API ID do Telegram deve conter apenas números.")
        return _redirect(request, "settings")
    cfg.telegram_api_id = api_id
    cfg.telegram_phone = request.POST.get("telegram_phone", "").strip()
    cfg.session_name = "scallora_affiliate_reader"
    if request.POST.get("telegram_api_hash", "").strip():
        cfg.telegram_api_hash = request.POST["telegram_api_hash"].strip()
    if request.POST.get("shopee_secret", "").strip():
        cfg.shopee_secret = request.POST["shopee_secret"].strip()
    cfg.shopee_app_id = request.POST.get("shopee_app_id", "").strip()
    cfg.shopee_sub_ids = [x.strip() for x in request.POST.get("shopee_sub_ids", "").split(",") if x.strip()][:5]
    cfg.amazon_tracking_tag = request.POST.get("amazon_tracking_tag", "").strip()
    cfg.conversion_enabled = request.POST.get("conversion_enabled") == "on"
    cfg.auto_backfill = request.POST.get("auto_backfill") == "on"
    try:
        cfg.backfill_limit = max(1, min(1000, int(request.POST.get("backfill_limit", "100"))))
        cfg.delay_mode = request.POST.get("delay_mode", "random")
        if cfg.delay_mode not in {"random", "none"}:
            raise ValueError
        cfg.delay_min_seconds = max(1, min(120, int(request.POST.get("delay_min_seconds", "5"))))
        cfg.delay_max_seconds = max(cfg.delay_min_seconds, min(300, int(request.POST.get("delay_max_seconds", "17"))))
    except (TypeError, ValueError):
        messages.error(request, "Limite ou intervalo de publicação inválido.")
        return _redirect(request, "settings")
    try:
        cfg.save()
    except ImproperlyConfigured as exc:
        messages.error(request, str(exc))
        return _redirect(request, "settings")
    messages.success(request, "Configurações de captação salvas com segurança.")
    return _redirect(request, "settings")


@superuser_required
@require_POST
def add_source(request):
    category = get_object_or_404(AffiliateCategory, pk=request.POST.get("category_id"), owner=request.user)
    chat_ref = request.POST.get("chat_ref", "").strip()
    display_name = request.POST.get("display_name", "").strip()
    if not chat_ref:
        messages.error(request, "Informe o @username, link público ou ID numérico da origem.")
    else:
        obj, created = AffiliateSource.objects.get_or_create(
            owner=request.user, chat_ref=chat_ref,
            defaults={"category": category, "display_name": display_name, "enabled": True},
        )
        if not created:
            obj.category, obj.display_name, obj.enabled = category, display_name or obj.display_name, True
            obj.save(update_fields=["category", "display_name", "enabled"])
        messages.success(request, "Origem cadastrada/atualizada.")
    return _redirect(request, f"category-{category.slug}")


@superuser_required
@require_POST
def delete_source(request, source_id):
    source = get_object_or_404(AffiliateSource, pk=source_id, owner=request.user)
    source.delete()
    messages.success(request, "Origem removida.")
    return _redirect(request, "sources")


@superuser_required
@require_POST
def toggle_category(request, category_id):
    category = get_object_or_404(AffiliateCategory, pk=category_id, owner=request.user)
    category.enabled = request.POST.get("enabled") == "1"
    category.save(update_fields=["enabled"])
    messages.success(request, f"Categoria {category.name}: {'ativa' if category.enabled else 'pausada'}.")
    return _redirect(request, f"category-{category.slug}")


@superuser_required
@require_POST
def add_category(request):
    name = request.POST.get("name", "").strip()
    slug = slugify(name).replace("-", "_")[:60]
    if not name or not slug:
        messages.error(request, "Informe um nome válido para a categoria.")
        return _redirect(request, "sources")
    category, created = AffiliateCategory.objects.get_or_create(owner=request.user, slug=slug, defaults={"name": name, "is_native": False, "enabled": True})
    messages.success(request, "Categoria criada." if created else "Essa categoria já existe.")
    return _redirect(request, f"category-{category.slug}")


@superuser_required
@require_POST
def add_destination(request):
    name = request.POST.get("name", "").strip()
    chat_id = request.POST.get("chat_id", "").strip()
    category_ids = request.POST.getlist("category_ids")
    if not name or not chat_id:
        messages.error(request, "Informe nome e ID/@username do destino.")
        return _redirect(request, "destinations")
    if not (chat_id.startswith("@") and len(chat_id) > 1 or chat_id.lstrip("-").isdigit()):
        messages.error(request, "Destino deve ser um chat_id numérico (normalmente -100...) ou @username público; link de convite não é um chat_id da Bot API.")
        return _redirect(request, "destinations")
    selected = list(AffiliateCategory.objects.filter(owner=request.user, pk__in=category_ids))
    if not selected:
        messages.error(request, "Associe pelo menos uma categoria ao destino.")
        return _redirect(request, "destinations")
    destination, created = AffiliateDestination.objects.get_or_create(
        owner=request.user, chat_id=chat_id, defaults={"name": name, "enabled": True},
    )
    if not created:
        destination.name = name
        destination.enabled = True
        destination.save(update_fields=["name", "enabled"])
    destination.categories.set(selected)
    messages.success(request, "Destino cadastrado e roteamento atualizado.")
    return _redirect(request, "destinations")


@superuser_required
@require_POST
def delete_destination(request, destination_id):
    destination = get_object_or_404(AffiliateDestination, pk=destination_id, owner=request.user)
    destination.delete()
    messages.success(request, "Destino removido.")
    return _redirect(request, "destinations")


@superuser_required
@require_POST
def add_template(request):
    category = get_object_or_404(AffiliateCategory, pk=request.POST.get("category_id"), owner=request.user)
    name = request.POST.get("name", "").strip()
    body = request.POST.get("body", "").strip()
    try:
        validate_template_body(body)
    except ValueError as exc:
        messages.error(request, str(exc))
        return _redirect(request, f"templates-{category.slug}")
    if not name:
        messages.error(request, "Informe um nome para o template.")
        return _redirect(request, f"templates-{category.slug}")
    AffiliateOfferTemplate.objects.create(owner=request.user, category=category, name=name[:120], body=body, is_native=False, active=True)
    messages.success(request, "Template personalizado criado.")
    return _redirect(request, f"templates-{category.slug}")


@superuser_required
@require_POST
def toggle_template(request, template_id):
    template = get_object_or_404(AffiliateOfferTemplate, pk=template_id, owner=request.user)
    template.active = request.POST.get("active") == "1"
    template.save(update_fields=["active"])
    messages.success(request, "Template atualizado.")
    return _redirect(request, f"templates-{template.category.slug}")


@superuser_required
@require_POST
def add_reference(request):
    marketplace = request.POST.get("marketplace", "").strip()
    source_url = request.POST.get("source_url", "").strip()
    affiliate_url = request.POST.get("affiliate_url", "").strip()
    allowed = {value for value, _label in AffiliateReference.MARKETPLACES}
    detected = identify_product_link(source_url)
    if marketplace not in allowed or detected != marketplace:
        messages.error(request, "A URL original precisa ser um link de produto permitido do marketplace selecionado.")
        return _redirect(request, "references")
    if identify_marketplace(affiliate_url) != marketplace:
        messages.error(request, "A URL afiliada deve pertencer ao mesmo marketplace.")
        return _redirect(request, "references")
    key = product_key(marketplace, source_url)
    AffiliateReference.objects.update_or_create(
        owner=request.user, marketplace=marketplace, product_key=key,
        defaults={"source_url": source_url, "affiliate_url": affiliate_url},
    )
    messages.success(request, "Referência de afiliado cadastrada.")
    return _redirect(request, "references")


@superuser_required
@require_POST
def delete_reference(request, reference_id):
    ref = get_object_or_404(AffiliateReference, pk=reference_id, owner=request.user)
    ref.delete()
    messages.success(request, "Referência removida.")
    return _redirect(request, "references")


@superuser_required
@require_POST
def submit_auth(request):
    _cfg, state = _ensure_owner_data(request.user)
    if state.status not in {"WAITING_CODE", "WAITING_PASSWORD"}:
        messages.error(request, "O worker não está aguardando código ou senha.")
        return _redirect(request, "connection")
    value = request.POST.get("auth_input", "").strip()
    action = request.POST.get("auth_action", "submit")
    if action == "resend":
        value = "__RESEND__"
    elif action == "cancel":
        value = "__CANCEL__"
    if not value:
        messages.error(request, "Informe o código ou a senha 2FA.")
        return _redirect(request, "connection")
    try:
        state.auth_input = value
        state.save(update_fields=["auth_input", "updated_at"])
    except ImproperlyConfigured as exc:
        messages.error(request, str(exc))
        return _redirect(request, "connection")
    messages.success(request, "Informação enviada ao processo de autenticação.")
    return _redirect(request, "connection")


@superuser_required
@require_POST
def start_worker(request):
    _cfg, state = _ensure_owner_data(request.user)
    state.refresh_from_db()
    if state.status in ACTIVE_STATUSES and state.pid:
        messages.warning(request, "O processo de captação já está ativo ou iniciando.")
        return _redirect(request, "connection")
    telegram = ConfiguracaoCanal.objects.filter(owner=request.user, canal="TELEGRAM", ativo=True).first()
    if not telegram or not telegram.token:
        messages.error(request, "Configure e ative o bot Telegram em Configurações do Scallora antes de iniciar.")
        return _redirect(request, "connection")
    cfg = _cfg
    if not cfg.telegram_api_id or not cfg.telegram_api_hash or not cfg.telegram_phone:
        messages.error(request, "Preencha API ID, API Hash e telefone da conta leitora na configuração da captação.")
        return _redirect(request, "settings")
    if not AffiliateSource.objects.filter(owner=request.user, enabled=True, category__enabled=True).exists():
        messages.error(request, "Cadastre e ative ao menos uma origem em categoria habilitada.")
        return _redirect(request, "sources")
    if not AffiliateDestination.objects.filter(owner=request.user, enabled=True, categories__enabled=True).exists():
        messages.error(request, "Cadastre ao menos um destino associado a uma categoria ativa.")
        return _redirect(request, "destinations")

    logs_dir = Path(settings.BASE_DIR) / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_path = logs_dir / f"affiliate_capture_{request.user.pk}.log"
    command = [sys.executable, str(Path(settings.BASE_DIR) / "manage.py"), "run_affiliate_capture", "--owner-id", str(request.user.pk)]
    popen_kwargs = {"cwd": str(settings.BASE_DIR), "stdin": subprocess.DEVNULL, "stdout": open(log_path, "a", encoding="utf-8"), "stderr": subprocess.STDOUT}
    if os.name == "nt":
        popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
    else:
        popen_kwargs["start_new_session"] = True
    log_handle = popen_kwargs["stdout"]
    state.status = "STARTING"
    state.pid = None
    state.stop_requested = False
    state.last_error = ""
    state.save(update_fields=["status", "pid", "stop_requested", "last_error", "updated_at"])
    try:
        process = subprocess.Popen(command, **popen_kwargs)
        log_handle.close()
        # O worker pode avançar para WAITING_CODE/RUNNING antes de o Popen retornar.
        # Atualize apenas PID sem sobrescrever o estado mais recente do processo.
        state.refresh_from_db()
        state.pid = process.pid
        state.save(update_fields=["pid", "updated_at"])
        messages.success(request, f"Worker solicitado. PID {process.pid}. Consulte a etapa de autenticação e os logs abaixo.")
    except Exception as exc:
        try:
            log_handle.close()
        except Exception:
            pass
        state.status = "ERROR"
        state.last_error = f"Não foi possível iniciar o worker: {type(exc).__name__}: {exc}"
        state.save(update_fields=["status", "last_error", "updated_at"])
        messages.error(request, state.last_error)
    return _redirect(request, "connection")


@superuser_required
@require_POST
def stop_worker(request):
    _cfg, state = _ensure_owner_data(request.user)
    if state.status not in ACTIVE_STATUSES:
        messages.info(request, "O worker já está parado.")
    else:
        state.stop_requested = True
        state.status = "STOPPING"
        state.save(update_fields=["stop_requested", "status", "updated_at"])
        messages.success(request, "Solicitação de parada enviada. O worker encerrará com segurança.")
    return _redirect(request, "connection")


@superuser_required
@require_POST
def request_replay(request):
    _cfg, state = _ensure_owner_data(request.user)
    if state.status != "RUNNING":
        messages.error(request, "A repescagem só pode ser solicitada enquanto a captura estiver monitorando.")
        return _redirect(request, "connection")
    try:
        limit = max(1, min(1000, int(request.POST.get("limit", "100"))))
    except ValueError:
        return HttpResponseBadRequest("Limite inválido.")
    state.replay_limit = limit
    state.replay_requested = True
    state.save(update_fields=["replay_limit", "replay_requested", "updated_at"])
    messages.success(request, f"Repescagem de até {limit} links solicitada. A captura em tempo real continua ativa.")
    return _redirect(request, "connection")


@superuser_required
@require_GET
def status_json(request):
    state = AffiliateRuntimeState.objects.filter(owner=request.user).first()
    if not state:
        return JsonResponse({"status": "STOPPED", "auth_kind": "", "auth_delivery": "", "last_error": ""})
    return JsonResponse({
        "status": state.status,
        "auth_kind": state.auth_kind,
        "auth_delivery": state.auth_delivery,
        "last_error": state.last_error,
        "last_heartbeat": state.last_heartbeat.isoformat() if state.last_heartbeat else "",
    })
