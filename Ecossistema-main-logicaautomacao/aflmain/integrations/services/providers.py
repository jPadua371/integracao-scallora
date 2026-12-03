"""Clientes oficiais e utilitários de transporte para integrações Scallora.

Nenhum cliente assume que endpoints de afiliados existam em APIs de seller.
As operações não cobertas por contrato oficial permanecem indisponíveis.
"""
from __future__ import annotations

import json
import time
from datetime import timedelta
from urllib.parse import urlencode

import requests
from django.conf import settings
from django.utils import timezone

from integrations.models import MarketplaceConnection


class IntegrationError(RuntimeError):
    def __init__(self, message: str, *, status_code: int | None = None, retryable: bool = False):
        super().__init__(message)
        self.status_code = status_code
        self.retryable = retryable


def request_json(
    method: str, url: str, *, headers=None, params=None, data=None,
    json_body=None, timeout=(5, 25), retry_safe=None,
):
    """Executa HTTP com timeout e retry apenas para operações seguras.

    GET/HEAD/OPTIONS podem ser repetidos por padrão. POSTs de OAuth/token não
    são repetidos: authorization codes e refresh tokens podem ser de uso único.
    Uma operação POST somente pode habilitar retry_safe explicitamente quando
    for leitura idempotente, como Creators API GetItems. O corpo da resposta não
    é incluído em exceções/logs. Retry-After é respeitado até 8 segundos.
    """
    retry_safe = method.upper() in {"GET", "HEAD", "OPTIONS"} if retry_safe is None else bool(retry_safe)
    last_error = None
    for attempt in range(3):
        try:
            response = requests.request(
                method, url, headers=headers, params=params, data=data,
                json=json_body, timeout=timeout,
            )
        except requests.RequestException as exc:
            last_error = IntegrationError("Falha de rede ao consultar o provedor.", retryable=retry_safe)
            if retry_safe and attempt < 2:
                time.sleep(0.5 * (2 ** attempt))
                continue
            raise last_error from exc
        if response.status_code == 429 or response.status_code in {500, 502, 503, 504}:
            retry_after = response.headers.get("Retry-After", "")
            try:
                wait = min(8.0, max(0.0, float(retry_after)))
            except (TypeError, ValueError):
                wait = min(4.0, 0.5 * (2 ** attempt))
            last_error = IntegrationError(
                "Provedor temporariamente indisponível ou limite de chamadas atingido.",
                status_code=response.status_code, retryable=retry_safe,
            )
            if retry_safe and attempt < 2:
                time.sleep(wait)
                continue
            raise last_error
        try:
            payload = response.json() if response.content else {}
        except ValueError as exc:
            raise IntegrationError(
                "O provedor respondeu em formato inesperado.", status_code=response.status_code,
            ) from exc
        if response.status_code >= 400:
            if response.status_code in {401, 403}:
                message = "Autorização recusada pelo provedor; revise conexão e escopos."
            elif response.status_code == 429:
                message = "Limite de chamadas do provedor atingido."
            else:
                message = f"O provedor recusou a operação (HTTP {response.status_code})."
            raise IntegrationError(message, status_code=response.status_code, retryable=response.status_code >= 500)
        if isinstance(payload, dict) and payload.get("error"):
            # Nunca expõe a mensagem crua do provedor, que pode conter credenciais.
            raise IntegrationError("O provedor retornou erro na operação.", status_code=response.status_code)
        return payload
    raise last_error or IntegrationError("Falha de comunicação com o provedor.")


def _now_expiry(payload, default_seconds=3600):
    try:
        seconds = max(60, int(payload.get("expires_in") or default_seconds))
    except (TypeError, ValueError):
        seconds = default_seconds
    return timezone.now() + timedelta(seconds=seconds)


def _ml_settings(credentials=None):
    # Sem payload explícito, aceita somente o fallback legado do .env.
    # Com payload de conta, todos os campos vêm daquela conta (sem mistura).
    if credentials is None:
        credentials = {
            "client_id": getattr(settings, "MERCADOLIVRE_CLIENT_ID", ""),
            "client_secret": getattr(settings, "MERCADOLIVRE_CLIENT_SECRET", ""),
            "redirect_uri": getattr(settings, "MERCADOLIVRE_REDIRECT_URI", ""),
        }
    client_id = credentials.get("client_id", "")
    secret = credentials.get("client_secret", "")
    redirect_uri = credentials.get("redirect_uri", "")
    if not all([client_id, secret, redirect_uri]):
        raise IntegrationError("Preencha Client ID, Client Secret e Redirect URI na aba Configurações > APIs externas.")
    return client_id, secret, redirect_uri


def _magalu_settings(credentials=None):
    if credentials is None:
        credentials = {
            "client_id": getattr(settings, "MAGALU_CLIENT_ID", ""),
            "client_secret": getattr(settings, "MAGALU_CLIENT_SECRET", ""),
            "redirect_uri": getattr(settings, "MAGALU_REDIRECT_URI", ""),
            "scopes": getattr(settings, "MAGALU_SCOPES", "open:order-order-seller:read"),
        }
    client_id = credentials.get("client_id", "")
    secret = credentials.get("client_secret", "")
    redirect_uri = credentials.get("redirect_uri", "")
    scopes = credentials.get("scopes", "open:order-order-seller:read")
    if not all([client_id, secret, redirect_uri]):
        raise IntegrationError("Preencha Client ID, Client Secret e Redirect URI na aba Configurações > APIs externas.")
    return client_id, secret, redirect_uri, scopes


def oauth_authorization_url(provider: str, state: str, credentials=None) -> str:
    if provider == "mercado_livre":
        client_id, _, redirect_uri = _ml_settings(credentials)
        return "https://auth.mercadolivre.com.br/authorization?" + urlencode({
            "response_type": "code", "client_id": client_id,
            "redirect_uri": redirect_uri, "state": state,
        })
    if provider == "magalu":
        client_id, _, redirect_uri, scopes = _magalu_settings(credentials)
        return "https://id.magalu.com/login?" + urlencode({
            "client_id": client_id, "redirect_uri": redirect_uri,
            "scope": scopes, "response_type": "code",
            "choose_tenants": "true", "state": state,
        })
    raise IntegrationError("Este provedor não usa o fluxo OAuth integrado.")


def exchange_oauth_code(provider: str, code: str, credentials=None) -> tuple[dict, dict]:
    if provider == "mercado_livre":
        client_id, secret, redirect_uri = _ml_settings(credentials)
        tokens = request_json(
            "POST", "https://api.mercadolibre.com/oauth/token",
            headers={"Accept": "application/json"},
            data={
                "grant_type": "authorization_code", "client_id": client_id,
                "client_secret": secret, "code": code, "redirect_uri": redirect_uri,
            },
        )
        profile = request_json(
            "GET", "https://api.mercadolibre.com/users/me",
            headers={"Authorization": f"Bearer {tokens.get('access_token', '')}"},
        )
        metadata = {
            "account_id": str(profile.get("id", "")),
            "nickname": str(profile.get("nickname", ""))[:180],
            "site_id": str(profile.get("site_id", "")),
        }
        return tokens, metadata
    if provider == "magalu":
        client_id, secret, redirect_uri, _ = _magalu_settings(credentials)
        tokens = request_json(
            "POST", "https://id.magalu.com/oauth/token",
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            json_body={
                "client_id": client_id, "client_secret": secret,
                "redirect_uri": redirect_uri, "code": code,
                "grant_type": "authorization_code",
            },
        )
        # A documentação atual não oferece um endpoint de identidade genérico
        # universal; a conta é marcada conectada após troca bem-sucedida do code.
        metadata = {"tenant_selected": True, "validation": "oauth_code_exchanged"}
        return tokens, metadata
    raise IntegrationError("Provedor OAuth desconhecido.")


def refresh_oauth_tokens(connection: MarketplaceConnection) -> None:
    credentials = connection.get_credentials()
    if connection.provider == "mercado_livre":
        client_id, secret, _ = _ml_settings(credentials)
        url = "https://api.mercadolibre.com/oauth/token"
        data = {
            "grant_type": "refresh_token", "client_id": client_id,
            "client_secret": secret, "refresh_token": connection.get_refresh_token(),
        }
        payload = request_json("POST", url, headers={"Accept": "application/json"}, data=data)
        # Mercado Livre rotaciona refresh token: sempre persistir o token novo.
        if not payload.get("refresh_token"):
            raise IntegrationError("O Mercado Livre não retornou o refresh token rotacionado; reconecte a conta.")
    elif connection.provider == "magalu":
        client_id, secret, _, _ = _magalu_settings(credentials)
        payload = request_json(
            "POST", "https://id.magalu.com/oauth/token",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            data={
                "grant_type": "refresh_token", "client_id": client_id,
                "client_secret": secret, "refresh_token": connection.get_refresh_token(),
            },
        )
    else:
        raise IntegrationError("Este provedor não oferece renovação OAuth por este fluxo.")
    old_refresh_token = connection.get_refresh_token()
    connection.set_access_token(payload.get("access_token", ""))
    connection.set_refresh_token(payload.get("refresh_token", old_refresh_token))
    connection.scopes = str(payload.get("scope", connection.scopes or ""))[:2000]
    connection.token_expires_at = _now_expiry(payload)
    connection.status = "connected"
    connection.save(update_fields=[
        "access_token", "refresh_token", "access_token_ciphertext", "refresh_token_ciphertext",
        "scopes", "token_expires_at", "status", "updated_at",
    ])


def issue_amazon_access_token(credentials: dict) -> dict:
    """Solicita token LwA com as credenciais recém-informadas sem gravá-las.

    Separar a chamada da persistência evita deixar token salvo sem o payload
    cifrado correspondente caso a aplicação seja interrompida entre saves.
    """
    if not credentials.get("client_id") or not credentials.get("client_secret") or not credentials.get("partner_tag"):
        raise IntegrationError("Credenciais Creators API incompletas.")
    token = request_json(
        "POST", "https://api.amazon.com/auth/o2/token",
        headers={"Content-Type": "application/json"},
        json_body={
            "grant_type": "client_credentials",
            "client_id": credentials["client_id"],
            "client_secret": credentials["client_secret"],
            "scope": "creatorsapi::default",
        },
    )
    if not token.get("access_token"):
        raise IntegrationError("Login with Amazon não retornou access token.")
    return token


def ensure_access_token(connection: MarketplaceConnection) -> str:
    if connection.provider == "amazon":
        payload = connection.get_credentials()
        if not payload.get("client_id") or not payload.get("client_secret") or not payload.get("partner_tag"):
            raise IntegrationError("Credenciais Creators API incompletas.")
        current_access_token = connection.get_access_token()
        if current_access_token and connection.token_expires_at and connection.token_expires_at > timezone.now() + timedelta(minutes=2):
            return current_access_token
        token = issue_amazon_access_token(payload)
        connection.set_access_token(token["access_token"])
        connection.token_expires_at = _now_expiry(token, 3600)
        connection.status = "connected"
        connection.scopes = str(token.get("scope", "creatorsapi::default"))
        connection.save(update_fields=["access_token", "access_token_ciphertext", "token_expires_at", "status", "scopes", "updated_at"])
        return connection.get_access_token()

    if not connection.get_access_token():
        raise IntegrationError("A conexão não possui token de acesso.")
    if connection.token_expires_at and connection.token_expires_at <= timezone.now() + timedelta(minutes=3):
        refresh_oauth_tokens(connection)
    return connection.get_access_token()


def amazon_get_items(connection: MarketplaceConnection, asin: str) -> dict:
    credentials = connection.get_credentials()
    token = ensure_access_token(connection)
    marketplace = str(credentials.get("marketplace") or "www.amazon.com.br")
    return request_json(
        "POST", "https://creatorsapi.amazon/catalog/v1/getItems",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "x-marketplace": marketplace,
        },
        json_body={
            "itemIds": [asin],
            "itemIdType": "ASIN",
            "marketplace": marketplace,
            "partnerTag": credentials["partner_tag"],
            "resources": ["itemInfo.title", "images.primary.large"],
        },
        retry_safe=True,
    )


def validate_affiliate_url(provider: str, url: str, credentials: dict) -> tuple[bool, str]:
    """Validação estrita para link gerado: domínio oficial + tag retornada pela API."""
    from urllib.parse import parse_qs, urlparse
    parsed = urlparse(url or "")
    if provider == "amazon":
        allowed = {"amazon.com.br"}
        host = (parsed.hostname or "").lower()
        if parsed.scheme.lower() != "https":
            return False, "A URL retornada precisa usar HTTPS."
        if not any(host == item or host.endswith("." + item) for item in allowed):
            return False, "A URL retornada não pertence ao domínio Amazon Brasil."
        tag = parse_qs(parsed.query).get("tag", [""])[0]
        if not tag or tag != credentials.get("partner_tag"):
            return False, "A URL não contém o partnerTag exato da conexão."
        return True, "URL retornada pela Creators API com partnerTag correspondente."
    return False, "Não há validador oficial implementado para este provedor."


def provider_capabilities():
    return {
        "amazon": {
            "label": "Amazon Associates / Creators API",
            "auth": "Credenciais da Creators API",
            "catalog": True, "affiliate_link": True, "history_api": False,
            "docs": "https://affiliate-program.amazon.com/creatorsapi/docs/en-us/get-started/using-curl",
            "note": "GetItems e detailPageURL da Creators API para ASIN identificável. O token LwA não prova sozinho acesso ao catálogo; comissões históricas não são oferecidas por este endpoint.",
            "live_tested": False,
            "test_status": "NÃO TESTADA, EXIGE API: credenciais reais e chamada GetItems autorizada.",
            "history_label": "Sem histórico de comissões por esta API",
        },
        "magalu": {
            "label": "Magalu",
            "auth": "OAuth 2.0 — ID Magalu",
            "catalog": False, "affiliate_link": False, "history_api": "seller_orders",
            "docs": "https://developers.magalu.com/docs/first-steps/create-an-application/authentication-authorization/index.html",
            "note": "OAuth e consulta de pedidos seller. A rota de pedidos é voltada a vendedores e não representa comissões de afiliados.",
            "live_tested": False,
            "test_status": "NÃO TESTADA, EXIGE API: app, tenant, escopo seller e credenciais autorizadas.",
            "history_label": "Pedidos seller (não comissões)",
        },
        "mercado_livre": {
            "label": "Mercado Livre",
            "auth": "OAuth 2.0 — Authorization Code",
            "catalog": False, "affiliate_link": False, "history_api": False,
            "docs": "https://developers.mercadolivre.com.br/pt_br/autenticacao-e-autorizacao",
            "note": "OAuth Authorization Code e consulta de identidade /users/me. Não há conector de comissões afiliadas implementado.",
            "live_tested": False,
            "test_status": "NÃO TESTADA NESTA ENTREGA, EXIGE API: app e conta autorizada.",
            "history_label": "Sem histórico por API nesta entrega",
        },
        "shopee": {
            "label": "Shopee",
            "auth": "Não configurado",
            "catalog": False, "affiliate_link": False, "history_api": False,
            "docs": "https://help.shopee.com.br/portal/10/article/128461-Passo-a-Passo-para-Gerar-Seus-Links-de-Afiliado",
            "note": "Geração manual de links está documentada no Portal/App de Afiliados. Não há conector técnico/API de afiliados validado nesta entrega.",
            "live_tested": False,
            "test_status": "NÃO IMPLEMENTADA / NÃO TESTADA, EXIGE API e contrato oficial.",
            "history_label": "Importação por arquivo Scallora",
        },
    }


def validate_connection(connection: MarketplaceConnection) -> dict:
    """Executa chamada não destrutiva de identidade/consulta para testar conexão."""
    token = ensure_access_token(connection)
    if connection.provider == "mercado_livre":
        profile = request_json(
            "GET", "https://api.mercadolibre.com/users/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        connection.external_account_id = str(profile.get("id", ""))
        connection.account_label = str(profile.get("nickname", ""))[:180]
        connection.metadata = {
            **(connection.metadata or {}),
            "site_id": str(profile.get("site_id", "")),
            "user_type": str(profile.get("user_type", "")),
        }
    elif connection.provider == "magalu":
        result = request_json(
            "GET", "https://api.magalu.com/seller/v1/orders",
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            params={"_limit": 1, "_offset": 0},
        )
        # O retorno é somente uma confirmação de leitura de pedidos seller.
        connection.metadata = {**(connection.metadata or {}), "last_validation": "seller_orders_read"}
        connection.metadata["validation_response_type"] = type(result).__name__
    elif connection.provider == "amazon":
        credentials = connection.get_credentials()
        if not credentials.get("partner_tag"):
            raise IntegrationError("partnerTag ausente.")
        # Token emitido para scope creatorsapi::default; não há operação de identidade.
        connection.metadata = {**(connection.metadata or {}), "last_validation": "creatorsapi_token_issued"}
    else:
        raise IntegrationError("Não existe validação oficial implementada para este provedor.")
    connection.status = "connected"
    connection.last_validated_at = timezone.now()
    connection.save(update_fields=["external_account_id", "account_label", "metadata", "status", "last_validated_at", "updated_at"])
    return connection.metadata or {}


def sync_magalu_seller_orders(connection: MarketplaceConnection, *, run=None, offset_start=0, page_size=20, max_pages=20) -> dict:
    """Importa pedidos de seller como registros externos separados de comissão de afiliado."""
    from decimal import Decimal, InvalidOperation
    from datetime import datetime
    from integrations.models import MarketplaceRecord
    from core.data_provenance import record_provenance, build_deduplication_key

    token = ensure_access_token(connection)
    created = updated = skipped = errors = total = 0
    offset = max(0, int(offset_start or 0))
    pages = 0
    while pages < max_pages:
        payload = request_json(
            "GET", "https://api.magalu.com/seller/v1/orders",
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            params={"_limit": page_size, "_offset": offset, "_sort": "purchased_at:asc"},
        )
        if isinstance(payload, list):
            orders = payload
        elif isinstance(payload, dict):
            orders = payload.get("results") or payload.get("items") or payload.get("data") or []
        else:
            orders = []
        if not isinstance(orders, list):
            raise IntegrationError("Formato de resposta de pedidos Magalu não reconhecido.")
        if not orders:
            break
        pages += 1
        for order in orders:
            total += 1
            external_id = str(order.get("code") or order.get("id") or "").strip()
            if not external_id:
                errors += 1
                continue
            raw_date = order.get("purchased_at") or order.get("created_at")
            occurred_at = None
            if raw_date:
                try:
                    occurred_at = datetime.fromisoformat(str(raw_date).replace("Z", "+00:00"))
                    if timezone.is_naive(occurred_at):
                        occurred_at = timezone.make_aware(occurred_at, timezone.get_current_timezone())
                except (ValueError, TypeError):
                    errors += 1
            amount = None
            currency = ""
            amounts = order.get("amounts") or {}
            # O contrato publicado de pedidos descreve total, normalizer e
            # currency diretamente em amounts. A forma aninhada é tolerada
            # somente para payloads legados/normalizados, sem estimar moeda.
            total_value = amounts.get("total")
            normalizer_value = amounts.get("normalizer") or "100"
            currency = str(amounts.get("currency") or "")[:3].upper()
            if isinstance(total_value, dict):
                currency = str(total_value.get("currency") or currency)[:3].upper()
                normalizer_value = total_value.get("normalizer") or normalizer_value
                total_value = total_value.get("total")
            try:
                raw_total = Decimal(str(total_value))
                normalizer = Decimal(str(normalizer_value))
                if normalizer > 0 and currency:
                    amount = (raw_total / normalizer).quantize(Decimal("0.01"))
            except (InvalidOperation, TypeError, ValueError, ArithmeticError):
                amount = None
            # Whitelist: nunca persistir comprador, documento, telefone ou endereço.
            safe_summary = {
                "order_code": external_id,
                "channel_id": str((order.get("channel") or {}).get("id", ""))[:100],
                "channel_alias": str((order.get("channel") or {}).get("alias", ""))[:120],
                "item_count": len(order.get("items") or []) if isinstance(order.get("items"), list) else None,
                "currency": currency,
            }
            hash_payload = {
                **safe_summary,
                "status": str(order.get("status") or "")[:80],
                "occurred_at": occurred_at.isoformat() if occurred_at else "",
                "amount": str(amount) if amount is not None else "",
            }
            payload_hash = __import__("hashlib").sha256(json.dumps(hash_payload, sort_keys=True).encode()).hexdigest()
            previous = MarketplaceRecord.objects.filter(
                connection=connection, entity_type="seller_order", external_id=external_id
            ).first()
            previous_hash = previous.source_hash if previous else None
            record, was_created = MarketplaceRecord.objects.update_or_create(
                connection=connection, entity_type="seller_order", external_id=external_id,
                defaults={
                    "user": connection.user, "occurred_at": occurred_at,
                    "status": str(order.get("status") or "")[:80],
                    "amount": amount, "currency": currency,
                    "summary": safe_summary, "source_hash": payload_hash,
                },
            )
            if was_created:
                created += 1
            elif previous_hash == payload_hash:
                skipped += 1
            else:
                updated += 1
            record_provenance(
                record, user=connection.user, source_system="marketplace_api",
                entity_type="seller_order", platform="magalu", external_id=external_id,
                source_reference=f"Magalu seller order {external_id}",
                payload=safe_summary, quality_status="imported",
                quality_note="Pedido de seller; não representa comissão de afiliado.",
            )
        if len(orders) < page_size:
            break
        offset += page_size
        if run is not None:
            run.checkpoint = {"offset": offset, "pages_completed": pages}
            run.save(update_fields=["checkpoint"])
    connection.last_sync_at = timezone.now()
    connection.status = "connected"
    connection.save(update_fields=["last_sync_at", "status", "updated_at"])
    return {
        "total": total, "created": created, "updated": updated,
        "skipped": skipped, "errors": errors, "pages": pages,
        "offset": offset, "partial": pages >= max_pages and len(orders) == page_size,
    }
