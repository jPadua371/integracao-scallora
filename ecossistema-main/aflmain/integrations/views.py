from __future__ import annotations

import json
import secrets
from datetime import datetime

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.data_provenance import (
    DataIdentityConflict, build_deduplication_key, create_data_relationship,
    record_provenance,
)
from core.credential_crypto import CredentialCipherError
from core.models import Afiliado, Produto
from ads_manager.models import MetaApplicationCredential
from integrations.forms import (
    AmazonConnectionForm, MarketplaceCredentialForm, MetaApplicationCredentialForm,
)
from integrations.models import AffiliateLinkAction, IntegrationSyncRun, IntegrationTutorial, MarketplaceConnection, MarketplaceRecord
from integrations.services.imports import confirm_historical_file, preview_historical_file
from integrations.services.amazon_catalog import extract_amazon_asin
from integrations.services.providers import (
    IntegrationError, amazon_get_items, exchange_oauth_code,
    oauth_authorization_url, provider_capabilities, sync_magalu_seller_orders,
    issue_amazon_access_token, validate_affiliate_url, validate_connection, _now_expiry,
)
from ltv.models import ImportBatch


PROVIDERS = {"amazon", "magalu", "mercado_livre", "shopee"}
PROVIDER_LABELS = dict(MarketplaceConnection.PROVIDERS)


def _provider_run(user, connection, provider, operation, source="api"):
    return IntegrationSyncRun.objects.create(
        user=user, connection=connection, provider=provider,
        source=source, operation=operation, status="running",
    )


def _credentials_ready_for_encryption():
    return bool(str(getattr(settings, "CREDENTIAL_ENCRYPTION_KEY", "") or "").strip())


def _safe_credentials(connection):
    try:
        return connection.get_credentials(), False
    except (CredentialCipherError, ImproperlyConfigured, ValueError):
        return {}, True


@login_required
def dashboard(request):
    providers = provider_capabilities()
    connection_rows = MarketplaceConnection.objects.filter(user=request.user).order_by("provider", "-is_active", "-created_at")
    connections = {}
    for item in connection_rows:
        connections.setdefault(item.provider, item)
    runs = IntegrationSyncRun.objects.filter(user=request.user).select_related("connection")[:25]
    latest_preview = IntegrationSyncRun.objects.filter(
        user=request.user, operation="history_import", status="preview"
    ).first()
    preview_batch = None
    if latest_preview:
        preview_batch = ImportBatch.objects.filter(
            user=request.user,
            pk=(latest_preview.checkpoint or {}).get("ltv_import_batch_id"),
            status="preview",
        ).first()
    capabilities = {
        "mercado_livre_configured": connection_rows.filter(provider="mercado_livre").exists() or bool(getattr(settings, "MERCADOLIVRE_CLIENT_ID", "") and getattr(settings, "MERCADOLIVRE_CLIENT_SECRET", "") and getattr(settings, "MERCADOLIVRE_REDIRECT_URI", "")),
        "magalu_configured": connection_rows.filter(provider="magalu").exists() or bool(getattr(settings, "MAGALU_CLIENT_ID", "") and getattr(settings, "MAGALU_CLIENT_SECRET", "") and getattr(settings, "MAGALU_REDIRECT_URI", "")),
        "encryption_configured": _credentials_ready_for_encryption(),
    }
    return render(request, "integrations/dashboard.html", {
        "providers": providers, "connections": connections,
        "connection_rows": connection_rows,
        "tutorials": {item.provider: item for item in IntegrationTutorial.objects.filter(active=True)},
        "runs": runs, "amazon_form": AmazonConnectionForm(), "capabilities": capabilities,
        "preview_run": latest_preview, "preview_batch": preview_batch,
        "recent_records": MarketplaceRecord.objects.filter(user=request.user).select_related("connection")[:20],
    })


@login_required
def credentials_settings(request):
    rows = MarketplaceConnection.objects.filter(user=request.user).order_by("provider", "-created_at")
    accounts = []
    for connection in rows:
        credentials, cipher_error = _safe_credentials(connection)
        accounts.append({
            "connection": connection,
            "credentials_saved": bool(connection.credentials_ciphertext or connection.credential_payload),
            "cipher_error": cipher_error,
            "fields": {
                "client_id": bool(credentials.get("client_id")),
                "client_secret": bool(credentials.get("client_secret")),
                "partner_tag": bool(credentials.get("partner_tag")),
                "marketplace": credentials.get("marketplace", "www.amazon.com.br"),
                "redirect_uri": credentials.get("redirect_uri", ""),
                "scopes": credentials.get("scopes", ""),
                "app_id": bool(credentials.get("app_id")),
                "app_secret": bool(credentials.get("app_secret")),
                "affiliate_id": bool(credentials.get("affiliate_id")),
            },
        })
    meta_apps = []
    for app in MetaApplicationCredential.objects.filter(user=request.user):
        app_values, cipher_error = _safe_meta_credentials(app)
        meta_apps.append({"app": app, "cipher_error": cipher_error, "has_connections": app.connected_accounts.exists(), "fields": {
            "app_id": app_values.get("app_id", ""),
            "api_version": app_values.get("api_version", "v25.0"),
            "redirect_uri": app_values.get("redirect_uri", ""),
            "scopes": ",".join(app_values.get("scopes", [])) if isinstance(app_values.get("scopes"), list) else app_values.get("scopes", ""),
        }})
    provider_specs = [
        {"key": "amazon", "label": PROVIDER_LABELS["amazon"], "description": "Creators API; a validação do token LwA pode ser testada ao salvar.", "accounts": [a for a in accounts if a["connection"].provider == "amazon"]},
        {"key": "mercado_livre", "label": PROVIDER_LABELS["mercado_livre"], "description": "OAuth seller para identidade e permissões; não gera link de afiliado automaticamente.", "accounts": [a for a in accounts if a["connection"].provider == "mercado_livre"]},
        {"key": "magalu", "label": PROVIDER_LABELS["magalu"], "description": "ID Magalu e leitura de pedidos seller quando os escopos forem autorizados.", "accounts": [a for a in accounts if a["connection"].provider == "magalu"]},
        {"key": "shopee", "label": PROVIDER_LABELS["shopee"], "description": "Campos preparados para credenciais da Open API. Conector técnico não implementado nem validado.", "accounts": [a for a in accounts if a["connection"].provider == "shopee"]},
    ]
    return render(request, "integrations/credentials.html", {
        "provider_specs": provider_specs,
        "meta_apps": meta_apps,
        "encryption_configured": _credentials_ready_for_encryption(),
        "meta_legacy_configured": bool(getattr(settings, "META_APP_ID", "") and getattr(settings, "META_APP_SECRET", "")),
    })


def _safe_meta_credentials(app):
    try:
        return app.get_credentials(), False
    except (CredentialCipherError, ImproperlyConfigured, ValueError):
        return {}, True


@login_required
@require_POST
def save_provider_credentials(request, provider):
    if provider not in PROVIDERS:
        messages.error(request, "Provedor não reconhecido.")
        return redirect("integrations:credentials_settings")
    if not _credentials_ready_for_encryption():
        messages.error(request, "A chave mestra CREDENTIAL_ENCRYPTION_KEY não está configurada no ambiente do servidor. Execute o inicializador local ou configure o secret manager.")
        return redirect("integrations:credentials_settings")

    connection_id = request.POST.get("connection_id") or None
    connection = None
    if connection_id:
        connection = get_object_or_404(MarketplaceConnection, pk=connection_id, user=request.user, provider=provider)
        old_credentials, cipher_error = _safe_credentials(connection)
        if cipher_error:
            messages.error(request, "Não foi possível abrir as credenciais salvas. Confira a chave mestra original antes de atualizar esta conta.")
            return redirect("integrations:credentials_settings")
    else:
        old_credentials = {}

    form = MarketplaceCredentialForm(request.POST, provider=provider, connection=connection)
    if not form.is_valid():
        errors = "; ".join(f"{field}: {', '.join(items)}" for field, items in form.errors.items())
        messages.error(request, f"Revise os campos de {PROVIDER_LABELS[provider]}: {errors}")
        return redirect("integrations:credentials_settings")

    credentials = dict(old_credentials)
    for key, value in form.cleaned_data.items():
        if key == "account_label":
            continue
        if value not in (None, ""):
            credentials[key] = value.strip() if isinstance(value, str) else value
    # Uma conta salva no painel precisa ser autossuficiente: não completar
    # credenciais ausentes com valores globais do .env (evita cruzar apps/contas).
    required_by_provider = {
        "mercado_livre": ("client_id", "client_secret", "redirect_uri"),
        "magalu": ("client_id", "client_secret", "redirect_uri"),
        "amazon": ("client_id", "client_secret", "partner_tag"),
        "shopee": ("app_id", "app_secret"),
    }
    missing = [key for key in required_by_provider[provider] if not credentials.get(key)]
    if missing:
        messages.error(request, "Preencha na própria conta os campos obrigatórios: " + ", ".join(missing) + ". Nenhum valor de outra conta ou do .env será combinado.")
        return redirect("integrations:credentials_settings")
    if provider == "magalu" and not credentials.get("scopes"):
        credentials["scopes"] = "open:order-order-seller:read"

    with transaction.atomic():
        if connection is None:
            connection = MarketplaceConnection.objects.create(
                user=request.user, provider=provider, status="not_connected",
                account_label=form.cleaned_data.get("account_label", "").strip(),
            )
        else:
            connection.account_label = form.cleaned_data.get("account_label", "").strip() or connection.account_label
        connection.set_credentials(credentials)
        if not connection.account_label:
            connection.account_label = {
                "amazon": credentials.get("partner_tag", "Amazon"),
                "mercado_livre": "Mercado Livre",
                "magalu": "Magalu",
                "shopee": credentials.get("affiliate_id") or "Shopee",
            }.get(provider, provider)
        connection.is_active = True
        connection.metadata = {**(connection.metadata or {}), "credential_fields_saved": True}
        connection.save(update_fields=["account_label", "credentials_ciphertext", "credential_payload", "is_active", "metadata", "updated_at"])

    if provider == "amazon":
        run = _provider_run(request.user, connection, provider, "validate", source="manual")
        try:
            token_payload = issue_amazon_access_token(credentials)
            connection.set_access_token(token_payload["access_token"])
            connection.set_refresh_token("")
            connection.token_expires_at = _now_expiry(token_payload, 3600)
            connection.scopes = str(token_payload.get("scope", "creatorsapi::default"))
            connection.status = "connected"
            connection.last_validated_at = timezone.now()
            connection.metadata = {**(connection.metadata or {}), "credential_version": "Creators API / LwA", "get_items_tested": False}
            connection.save(update_fields=["access_token", "refresh_token", "access_token_ciphertext", "refresh_token_ciphertext", "token_expires_at", "scopes", "status", "last_validated_at", "metadata", "updated_at"])
            run.finish("success", total_items=1, created_items=1)
            messages.success(request, "Credenciais salvas e aceitas pelo Login with Amazon. GetItems ainda NÃO TESTADO, EXIGE API/conta elegível.")
        except (IntegrationError, ImproperlyConfigured, ValueError) as exc:
            connection.status = "error"
            connection.metadata = {**(connection.metadata or {}), "credential_validation_error": str(exc)[:300]}
            connection.save(update_fields=["status", "metadata", "updated_at"])
            run.finish("failed", error_message=str(exc), error_items=1)
            messages.warning(request, f"Credenciais foram criptografadas e salvas, mas a validação LwA falhou: {exc}")
    elif provider in {"magalu", "mercado_livre"}:
        connection.status = "not_connected"
        connection.save(update_fields=["status", "updated_at"])
        messages.success(request, "Credenciais criptografadas e salvas. Autorize esta conta pelo botão OAuth correspondente para validar a conexão.")
    else:
        connection.status = "not_connected"
        connection.metadata = {**(connection.metadata or {}), "api_validation": "not_tested_requires_official_api", "affiliate_api_connector": "not_implemented"}
        connection.save(update_fields=["status", "metadata", "updated_at"])
        messages.warning(request, "Credenciais Shopee salvas criptografadas. API afiliados NÃO TESTADA, EXIGE contrato/credenciais oficiais; o conector automático ainda não está implementado.")
    return redirect("integrations:credentials_settings")


@login_required
@require_POST
def save_meta_application(request):
    if not _credentials_ready_for_encryption():
        messages.error(request, "Configure CREDENTIAL_ENCRYPTION_KEY no ambiente antes de armazenar aplicativos Meta.")
        return redirect("integrations:credentials_settings")
    application_id = request.POST.get("application_id") or None
    app = get_object_or_404(MetaApplicationCredential, pk=application_id, user=request.user) if application_id else None
    old, cipher_error = _safe_meta_credentials(app) if app else ({}, False)
    if cipher_error:
        messages.error(request, "Não foi possível abrir o aplicativo salvo. Não substituí os segredos existentes.")
        return redirect("integrations:credentials_settings")
    form = MetaApplicationCredentialForm(request.POST)
    if not form.is_valid():
        errors = "; ".join(f"{field}: {', '.join(items)}" for field, items in form.errors.items())
        messages.error(request, f"Revise os campos do aplicativo Meta: {errors}")
        return redirect("integrations:credentials_settings")
    secret = form.cleaned_data.get("app_secret") or old.get("app_secret", "")
    if not secret:
        messages.error(request, "Informe o App Secret para um novo aplicativo Meta.")
        return redirect("integrations:credentials_settings")
    next_app_id = form.cleaned_data["app_id"].strip()
    if app and app.connected_accounts.exists() and old.get("app_id") and old.get("app_id") != next_app_id:
        messages.error(
            request,
            "Este aplicativo já possui contas Meta conectadas. Para trocar o App ID sem associar tokens antigos à nova aplicação, cadastre outro aplicativo e conecte novamente.",
        )
        return redirect("integrations:credentials_settings")
    payload = {
        "app_id": next_app_id,
        "app_secret": secret,
        "api_version": form.cleaned_data["api_version"].strip().lstrip("/"),
        "redirect_uri": form.cleaned_data["redirect_uri"].strip(),
        "scopes": [scope.strip() for scope in form.cleaned_data["scopes"].split(",") if scope.strip()],
    }
    label = form.cleaned_data["label"].strip()
    try:
        with transaction.atomic():
            if app is None:
                app = MetaApplicationCredential.objects.create(user=request.user, label=label, credentials_ciphertext="")
            app.label = label
            app.set_credentials(payload)
            app.is_active = True
            app.save(update_fields=["label", "credentials_ciphertext", "is_active", "updated_at"])
        messages.success(request, "Aplicativo Meta salvo/atualizado com credenciais criptografadas. O OAuth real ainda exige homologação com a sua aplicação.")
    except Exception as exc:
        messages.error(request, f"Não foi possível salvar o aplicativo Meta: {exc}")
    return redirect("integrations:credentials_settings")


@login_required
@require_POST
def toggle_marketplace_account(request, provider, connection_id):
    connection = get_object_or_404(MarketplaceConnection, pk=connection_id, user=request.user, provider=provider)
    connection.is_active = not connection.is_active
    connection.save(update_fields=["is_active", "updated_at"])
    messages.success(request, "Conta ativada para novas operações." if connection.is_active else "Conta desativada para novas operações. Os dados foram preservados.")
    return redirect("integrations:credentials_settings")


@login_required
@require_POST
def remove_marketplace_account(request, provider, connection_id):
    connection = get_object_or_404(MarketplaceConnection, pk=connection_id, user=request.user, provider=provider)
    label = connection.account_label or connection.get_provider_display()
    connection.delete()
    messages.success(request, f"Conta {label} removida do Scallora. Revogue o acesso também no painel do provedor; exclusão local não garante revogação remota.")
    return redirect("integrations:credentials_settings")


@login_required
@require_POST
def remove_meta_application(request, application_id):
    app = get_object_or_404(MetaApplicationCredential, pk=application_id, user=request.user)
    if app.connected_accounts.exists():
        app.is_active = False
        app.save(update_fields=["is_active", "updated_at"])
        messages.warning(request, "Aplicativo desativado. As conexões existentes preservam o vínculo criptográfico e não usarão a aplicação em novas conexões.")
    else:
        app.delete()
        messages.success(request, "Aplicativo Meta removido do Scallora.")
    return redirect("integrations:credentials_settings")


@login_required
@require_POST
def save_amazon_connection(request):
    # Compatibilidade com o formulário legado no dashboard.
    form = AmazonConnectionForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Revise os campos das credenciais Amazon.")
        return redirect("integrations:credentials_settings")
    data = request.POST.copy()
    data.update({key: str(value) for key, value in form.cleaned_data.items()})
    return redirect("integrations:credentials_settings")


@login_required
def oauth_start(request, provider, connection_id):
    if provider not in {"magalu", "mercado_livre"}:
        messages.error(request, "Este provedor não usa OAuth integrado nesta versão.")
        return redirect("integrations:credentials_settings")
    if not _credentials_ready_for_encryption():
        messages.error(request, "Configure CREDENTIAL_ENCRYPTION_KEY antes de iniciar OAuth.")
        return redirect("integrations:credentials_settings")
    connection = get_object_or_404(MarketplaceConnection, pk=connection_id, user=request.user, provider=provider, is_active=True)
    credentials, cipher_error = _safe_credentials(connection)
    if cipher_error:
        messages.error(request, "Não foi possível ler as credenciais criptografadas desta conta.")
        return redirect("integrations:credentials_settings")
    state = secrets.token_urlsafe(32)
    session_key = f"integration_oauth_{provider}_{connection.pk}"
    request.session[session_key] = {"state": state, "started_at": timezone.now().isoformat(), "connection_id": connection.pk}
    connection.status = "pending"
    connection.save(update_fields=["status", "updated_at"])
    try:
        oauth_credentials = credentials
        return redirect(oauth_authorization_url(provider, state, credentials=oauth_credentials))
    except IntegrationError as exc:
        connection.status = "not_connected"
        connection.save(update_fields=["status", "updated_at"])
        messages.error(request, str(exc))
        return redirect("integrations:credentials_settings")


@login_required
def oauth_callback(request, provider):
    if provider not in {"magalu", "mercado_livre"}:
        messages.error(request, "Callback OAuth inválido.")
        return redirect("integrations:credentials_settings")
    received = request.GET.get("state", "")
    # Localiza a sessão exata pelo state (permite abrir mais de uma conta
    # OAuth do mesmo provedor em abas diferentes sem cruzar connection_id).
    session_data = None
    for key in list(request.session.keys()):
        if not key.startswith(f"integration_oauth_{provider}_"):
            continue
        candidate = request.session.get(key) or {}
        if secrets.compare_digest(str(candidate.get("state", "")), str(received)):
            session_data = request.session.pop(key, None)
            break
    if not session_data:
        messages.error(request, "Sessão OAuth não encontrada. Inicie a conexão novamente.")
        return redirect("integrations:credentials_settings")
    expected = session_data.get("state", "")
    started_at = session_data.get("started_at", "")
    try:
        started = datetime.fromisoformat(started_at)
        expired = (timezone.now() - started).total_seconds() > 600
    except (TypeError, ValueError):
        expired = True
    if expired or not expected or not received or not secrets.compare_digest(str(expected), str(received)):
        messages.error(request, "Estado OAuth inválido ou expirado. Inicie a conexão novamente.")
        return redirect("integrations:credentials_settings")
    connection = get_object_or_404(MarketplaceConnection, pk=session_data.get("connection_id"), user=request.user, provider=provider)
    if request.GET.get("error"):
        connection.status = "not_connected"
        connection.save(update_fields=["status", "updated_at"])
        messages.error(request, "A autorização foi recusada ou cancelada no marketplace.")
        return redirect("integrations:credentials_settings")
    code = request.GET.get("code", "").strip()
    if not code:
        messages.error(request, "O marketplace não retornou o código de autorização.")
        return redirect("integrations:credentials_settings")
    credentials, cipher_error = _safe_credentials(connection)
    if cipher_error:
        messages.error(request, "As credenciais desta conta não puderam ser descriptografadas.")
        return redirect("integrations:credentials_settings")
    run = _provider_run(request.user, connection, provider, "oauth")
    try:
        oauth_credentials = credentials
        tokens, metadata = exchange_oauth_code(provider, code, credentials=oauth_credentials)
        if not tokens.get("access_token"):
            raise IntegrationError("A resposta OAuth não contém access token.")
        if provider == "mercado_livre" and not tokens.get("refresh_token"):
            raise IntegrationError("O Mercado Livre não retornou refresh token; não é seguro concluir a conexão sem renovação.")
        connection.set_access_token(tokens["access_token"])
        connection.set_refresh_token(tokens.get("refresh_token", ""))
        connection.token_expires_at = _now_expiry(tokens, 7200 if provider == "magalu" else 21600)
        connection.scopes = str(tokens.get("scope", credentials.get("scopes", "")))[:2000]
        connection.external_account_id = str(metadata.get("account_id", ""))[:180]
        connection.account_label = str(metadata.get("nickname", "") or metadata.get("account_id", "") or connection.account_label)[:180]
        connection.metadata = {**(connection.metadata or {}), **metadata}
        connection.status = "connected"
        connection.last_validated_at = timezone.now() if provider == "mercado_livre" else None
        connection.last_used_at = timezone.now()
        connection.save()
        run.finish("success", total_items=1, created_items=1)
        if provider == "magalu":
            messages.success(request, "Autorização ID Magalu concluída. A leitura de pedidos e os escopos serão testados na sincronização.")
        else:
            messages.success(request, "Conta Mercado Livre autorizada e identidade validada por /users/me.")
    except (IntegrationError, ImproperlyConfigured, ValueError, CredentialCipherError) as exc:
        connection.status = "error"
        connection.save(update_fields=["status", "updated_at"])
        run.finish("failed", error_message=str(exc), error_items=1)
        messages.error(request, str(exc))
    return redirect("integrations:credentials_settings")


@login_required
@require_POST
def validate_marketplace_connection(request, provider, connection_id):
    connection = get_object_or_404(MarketplaceConnection, pk=connection_id, user=request.user, provider=provider, is_active=True)
    run = _provider_run(request.user, connection, provider, "validate")
    try:
        metadata = validate_connection(connection)
        run.summary = {"validated": True, "metadata_keys": sorted(metadata.keys())}
        run.save(update_fields=["summary"])
        run.finish("success", total_items=1, created_items=1)
        if provider == "amazon":
            messages.success(request, "Token Login with Amazon aceito. GetItems continua NÃO TESTADO até uma consulta real de catálogo.")
        elif provider == "magalu":
            messages.success(request, "Leitura oficial de pedidos seller respondeu. Isso não comprova acesso a comissões de afiliados.")
        else:
            messages.success(request, "OAuth e endpoint oficial /users/me responderam para esta conta.")
    except (IntegrationError, ImproperlyConfigured, ValueError, CredentialCipherError) as exc:
        if getattr(exc, "status_code", None) in {401, 403}:
            connection.status = "reauth_required"
            connection.save(update_fields=["status", "updated_at"])
        run.finish("failed", error_message=str(exc), error_items=1)
        messages.error(request, str(exc))
    return redirect("integrations:dashboard")


@login_required
@require_POST
def sync_magalu_orders(request, connection_id):
    connection = get_object_or_404(MarketplaceConnection, pk=connection_id, user=request.user, provider="magalu", status="connected", is_active=True)
    latest_run = IntegrationSyncRun.objects.filter(
        user=request.user, connection=connection, operation="marketplace_sync",
    ).order_by("-started_at", "-pk").first()
    previous = latest_run if latest_run and latest_run.status in {"warning", "failed"} else None
    offset_start = (previous.checkpoint or {}).get("offset", 0) if previous else 0
    run = _provider_run(request.user, connection, "magalu", "marketplace_sync")
    run.checkpoint = {"offset": offset_start, "resumed_from_run": previous.pk if previous else None}
    run.save(update_fields=["checkpoint"])
    try:
        result = sync_magalu_seller_orders(connection, run=run, offset_start=offset_start)
        run.summary = result
        run.save(update_fields=["summary"])
        run.finish(
            "warning" if result["partial"] or result["errors"] else "success",
            total_items=result["total"], created_items=result["created"],
            updated_items=result["updated"], skipped_items=result["skipped"], error_items=result["errors"],
        )
        messages.success(request, f"Pedidos seller sincronizados: {result['created']} novos, {result['updated']} atualizados, {result['skipped']} sem alteração.")
        if result["partial"]:
            messages.warning(request, "Limite de páginas por execução alcançado. Execute novamente para continuar do checkpoint.")
    except (IntegrationError, DataIdentityConflict, ImproperlyConfigured, ValueError, CredentialCipherError) as exc:
        run.finish("failed", error_message=str(exc), error_items=1)
        if getattr(exc, "status_code", None) in {401, 403}:
            connection.status = "reauth_required"
            connection.save(update_fields=["status", "updated_at"])
        messages.error(request, str(exc))
    return redirect("integrations:dashboard")


@login_required
@require_POST
def disconnect_marketplace(request, provider, connection_id):
    connection = get_object_or_404(MarketplaceConnection, pk=connection_id, user=request.user, provider=provider)
    connection.set_access_token("")
    connection.set_refresh_token("")
    connection.token_expires_at = None
    connection.status = "revoked"
    connection.save(update_fields=["access_token", "refresh_token", "access_token_ciphertext", "refresh_token_ciphertext", "token_expires_at", "status", "updated_at"])
    messages.warning(request, "Tokens locais foram revogados. As credenciais da conta foram preservadas para permitir reconexão. Revogue também no painel do provedor quando disponível.")
    return redirect("integrations:dashboard")


@login_required
@require_POST
def historical_import_preview(request):
    provider = request.POST.get("provider", "")
    uploaded_file = request.FILES.get("file")
    if not uploaded_file:
        messages.error(request, "Selecione um CSV ou XLSX para importar.")
        return redirect("integrations:dashboard")
    try:
        result = preview_historical_file(uploaded_file, request.user, provider)
        existing = result.get("existing")
        if existing:
            messages.info(request, f"Este arquivo já foi processado ou está aguardando confirmação. Execução #{existing.pk}: {existing.get_status_display()}.")
        else:
            messages.success(request, f"Prévia criada com {result['batch'].total_rows} linha(s). Revise os erros antes de confirmar.")
    except (ValidationError, ValueError) as exc:
        messages.error(request, "; ".join(exc.messages) if isinstance(exc, ValidationError) else str(exc))
    return redirect("integrations:dashboard")


@login_required
@require_POST
def historical_import_confirm(request, run_id):
    run = get_object_or_404(IntegrationSyncRun, pk=run_id, user=request.user, operation="history_import", status="preview")
    try:
        result = confirm_historical_file(run, request.user)
        messages.success(request, f"Importação concluída: {result['imported']} novas, {result['updated']} atualizadas e {result['skipped']} sem alteração.")
    except (ValidationError, ValueError) as exc:
        messages.error(request, "; ".join(exc.messages) if isinstance(exc, ValidationError) else str(exc))
    return redirect("integrations:dashboard")


@login_required
@require_POST
def generate_amazon_affiliate_link(request, product_id):
    product = get_object_or_404(Produto, pk=product_id, owner=request.user)
    if "amazon" not in str(product.marketplace or "").lower():
        messages.error(request, "A geração automática nesta versão está disponível apenas para produtos identificados como Amazon.")
        return redirect("produtos_quentes")
    asin = extract_amazon_asin(product.url_produto)
    if not asin:
        messages.error(request, "Não foi possível identificar um ASIN de 10 caracteres na URL deste produto.")
        return redirect("produtos_quentes")

    candidates = list(MarketplaceConnection.objects.filter(
        user=request.user, provider="amazon", status="connected", is_active=True,
    ).order_by("pk"))
    # Só contas integralmente descriptografáveis participam da rotação. A conta
    # selecionada permanece associada a toda a operação e seus valores nunca
    # são combinados com os de outro registro.
    usable = []
    for candidate in candidates:
        credentials, cipher_error = _safe_credentials(candidate)
        if not cipher_error and credentials.get("client_id") and credentials.get("client_secret") and credentials.get("partner_tag"):
            usable.append((candidate, credentials))
    if not usable:
        messages.error(request, "Não há conta Amazon ativa e conectada com credenciais válidas. Configure mais de uma conta em Configurações > APIs externas.")
        return redirect("integrations:credentials_settings")
    connection, credentials = secrets.choice(usable)
    action = AffiliateLinkAction.objects.create(
        user=request.user, connection=connection, product=product,
        provider="amazon", state="product_found",
        validation_note="Conta Amazon selecionada aleatoriamente entre as contas ativas; todos os dados desta operação pertencem a ela.",
    )
    connection.last_used_at = timezone.now()
    connection.save(update_fields=["last_used_at", "updated_at"])
    action.state = "eligibility_unknown"
    action.external_reference = asin
    action.validation_note = f"Conta selecionada: {connection.account_label or connection.pk}. Elegibilidade depende da Creators API."
    action.save(update_fields=["state", "external_reference", "validation_note", "updated_at"])
    run = _provider_run(request.user, connection, "amazon", "affiliate_link")
    try:
        response = amazon_get_items(connection, asin)
        items = ((response.get("itemsResult") or {}).get("items") or []) if isinstance(response, dict) else []
        item = next((entry for entry in items if str(entry.get("asin", "")).upper() == asin), None)
        if not item:
            action.state = "rejected"
            action.validation_note = "Creators API não retornou o ASIN solicitado."
            action.save(update_fields=["state", "validation_note", "updated_at"])
            run.finish("warning", total_items=1, error_items=1)
            messages.warning(request, "A Creators API não retornou o ASIN solicitado. Nenhum link foi criado.")
            return redirect("produtos_quentes")
        link_url = str(item.get("detailPageURL") or "")
        action.state = "link_generated" if link_url else "rejected"
        action.link_url = link_url
        action.validation_note = "URL retornada pela Creators API; conferindo domínio e Partner Tag da mesma conta selecionada."
        action.save(update_fields=["state", "link_url", "validation_note", "updated_at"])
        valid, note = validate_affiliate_url("amazon", link_url, credentials)
        if not valid:
            action.validation_note = note
            action.save(update_fields=["validation_note", "updated_at"])
            run.finish("warning", total_items=1, error_items=1)
            messages.warning(request, f"A API respondeu, mas a URL não passou pela validação do Partner Tag da conta selecionada: {note}")
            return redirect("produtos_quentes")
        affiliate, _ = Afiliado.objects.update_or_create(
            produto=product,
            defaults={"link_afiliado": link_url, "status": "OK"},
        )
        action.state = "link_validated"
        action.validation_note = f"{note} Conta: {connection.account_label or connection.pk}."
        action.save(update_fields=["state", "validation_note", "updated_at"])
        record_provenance(
            affiliate, user=request.user, source_system="amazon_creators_api",
            platform="amazon", entity_type="affiliate_link",
            deduplication_key=build_deduplication_key(
                product_id=product.pk, asin=asin,
                partner_tag=credentials.get("partner_tag"), provider="amazon", relation="affiliate_link",
            ),
            source_reference=f"Creators API GetItems ASIN {asin}; marketplace_connection={connection.pk}",
            payload={"asin": asin, "partner_tag": credentials.get("partner_tag"), "link_url": link_url, "connection_id": connection.pk},
            quality_status="confirmed", quality_note=note,
        )
        try:
            create_data_relationship(
                product, affiliate, user=request.user, relationship_type="product_link",
                match_method="external_id",
                evidence_reference=f"Amazon Creators API GetItems retornou detailPageURL para ASIN {asin}", confidence=100,
            )
        except DataIdentityConflict:
            pass
        run.finish("success", total_items=1, created_items=1)
        connection.last_sync_at = timezone.now()
        connection.save(update_fields=["last_sync_at", "updated_at"])
        messages.success(request, f"URL oficial retornada e Partner Tag conferido usando a conta {connection.account_label or connection.pk}. A elegibilidade de comissão depende das regras do programa.")
    except (IntegrationError, DataIdentityConflict, ImproperlyConfigured, ValueError, CredentialCipherError) as exc:
        run.finish("failed", error_message=str(exc), error_items=1)
        if getattr(exc, "status_code", None) in {401, 403}:
            connection.status = "reauth_required"
            connection.save(update_fields=["status", "updated_at"])
        messages.error(request, str(exc))
    return redirect("produtos_quentes")
