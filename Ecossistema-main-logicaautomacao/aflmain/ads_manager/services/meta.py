import hashlib
import hmac
from urllib.parse import parse_qsl, urlencode, urlsplit

import requests
from django.conf import settings


class MetaAPIError(RuntimeError):
    def __init__(self, message, code=None, subcode=None, fbtrace_id=None, http_status=None):
        super().__init__(message)
        self.code = code
        self.subcode = subcode
        self.fbtrace_id = fbtrace_id
        self.http_status = http_status


class MetaClient:
    """Cliente HTTP pequeno para a Graph/Marketing API da Meta."""

    def __init__(self, access_token: str, timeout: int = 25, *, app_secret=None, api_version=None, appsecret_proof=None):
        if not access_token:
            raise ValueError("Access token não informado.")
        self.access_token = access_token
        self.timeout = timeout
        self.app_secret = settings.META_APP_SECRET if app_secret is None else app_secret
        self.api_version = (api_version or settings.META_API_VERSION).strip("/")
        self.use_appsecret_proof = settings.META_APPSECRET_PROOF if appsecret_proof is None else bool(appsecret_proof)
        self.base_url = f"https://graph.facebook.com/{self.api_version}/"
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "TrafegoPagoBase/0.1"})

    def _params(self, params=None):
        result = dict(params or {})
        result["access_token"] = self.access_token
        if self.use_appsecret_proof and self.app_secret:
            result["appsecret_proof"] = hmac.new(
                self.app_secret.encode("utf-8"),
                self.access_token.encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
        return result

    def request(self, method: str, path: str, params=None, data=None):
        url = path if path.startswith("https://") else self.base_url + path.lstrip("/")
        try:
            response = self.session.request(
                method=method.upper(), url=url,
                params=self._params(params), data=data,
                timeout=self.timeout,
            )
        except requests.Timeout as exc:
            raise MetaAPIError("A Meta demorou para responder. Tente novamente.") from exc
        except requests.RequestException as exc:
            raise MetaAPIError("Não foi possível conectar à API da Meta.") from exc

        try:
            payload = response.json()
        except ValueError as exc:
            raise MetaAPIError("A Meta retornou uma resposta que não pôde ser interpretada.", http_status=response.status_code) from exc

        if not response.ok or "error" in payload:
            error = payload.get("error", {})
            message = error.get("error_user_msg") or error.get("message") or "A Meta recusou a solicitação."
            raise MetaAPIError(
                message=message,
                code=error.get("code"),
                subcode=error.get("error_subcode"),
                fbtrace_id=error.get("fbtrace_id"),
                http_status=response.status_code,
            )
        return payload

    def get_all(self, path: str, params=None, max_pages: int = 10):
        """Percorre páginas sem expor a URL de paginação/token em logs."""
        items = []
        payload = self.request("GET", path, params=params)
        items.extend(payload.get("data", []))
        pages = 1
        next_url = payload.get("paging", {}).get("next")
        while next_url and pages < max_pages:
            # Só seguimos paginação do host oficial. O token da URL recebida é
            # removido e reaplicado pela camada de autenticação deste cliente.
            parsed = urlsplit(next_url)
            if parsed.scheme != "https" or parsed.netloc != "graph.facebook.com":
                raise MetaAPIError("A Meta retornou um endereço de paginação inesperado.")
            page_params = {
                key: value for key, value in parse_qsl(parsed.query, keep_blank_values=True)
                if key not in {"access_token", "appsecret_proof"}
            }
            clean_url = f"https://graph.facebook.com{parsed.path}"
            payload = self.request("GET", clean_url, params=page_params)
            items.extend(payload.get("data", []))
            next_url = payload.get("paging", {}).get("next")
            pages += 1
        if next_url:
            raise MetaAPIError(
                "A Meta retornou mais páginas do que o limite seguro desta consulta. "
                "O sincronismo foi interrompido para preservar os dados já salvos."
            )
        return items

    def me(self):
        return self.request("GET", "me", {"fields": "id,name"})

    def permissions(self):
        return self.get_all("me/permissions", {"limit": 100})

    def businesses(self):
        return self.get_all("me/businesses", {"fields": "id,name", "limit": 100})

    def ad_accounts(self):
        return self.get_all(
            "me/adaccounts",
            {"fields": "id,name,account_status,currency,timezone_name,disable_reason", "limit": 100},
        )

    def pages(self):
        return self.get_all(
            "me/accounts",
            {"fields": "id,name,instagram_business_account{id,username}", "limit": 100},
        )

    def campaigns(self, ad_account_id: str):
        account_id = ad_account_id if ad_account_id.startswith("act_") else f"act_{ad_account_id}"
        return self.get_all(
            f"{account_id}/campaigns",
            {"fields": "id,name,objective,status,effective_status,daily_budget,lifetime_budget,created_time", "limit": 100},
            max_pages=100,
        )

    def insights(self, ad_account_id: str, date_preset: str = "last_30d"):
        account_id = ad_account_id if ad_account_id.startswith("act_") else f"act_{ad_account_id}"
        return self.request(
            "GET", f"{account_id}/insights",
            {
                "fields": "impressions,reach,clicks,spend,cpc,cpm,ctr,actions",
                "date_preset": date_preset,
                "level": "account",
            },
        ).get("data", [])


def _oauth_config(credentials=None):
    if credentials is None:
        return {
            "app_id": settings.META_APP_ID,
            "app_secret": settings.META_APP_SECRET,
            "api_version": settings.META_API_VERSION,
            "redirect_uri": settings.META_REDIRECT_URI,
            "scopes": settings.META_SCOPES,
        }
    return {
        "app_id": credentials.get("app_id", ""),
        "app_secret": credentials.get("app_secret", ""),
        # Defaults fixos para aplicações cadastradas no painel; não completar
        # um app com versão/escopos do .env de outra configuração.
        "api_version": credentials.get("api_version") or "v25.0",
        "redirect_uri": credentials.get("redirect_uri", ""),
        "scopes": credentials.get("scopes") or [
            "ads_read", "business_management", "pages_show_list",
            "pages_read_engagement", "instagram_basic",
        ],
    }


def build_oauth_url(state: str, credentials=None) -> str:
    cfg = _oauth_config(credentials)
    if not cfg["app_id"] or not cfg["app_secret"] or not cfg["redirect_uri"]:
        raise RuntimeError("Configure uma aplicação Meta na aba Configurações > APIs externas.")
    params = {
        "client_id": cfg["app_id"],
        "redirect_uri": cfg["redirect_uri"],
        "state": state,
        "response_type": "code",
        "scope": ",".join(cfg["scopes"]) if isinstance(cfg["scopes"], (list, tuple)) else str(cfg["scopes"]),
    }
    return "https://www.facebook.com/" + str(cfg["api_version"]).strip("/") + "/dialog/oauth?" + urlencode(params)


def exchange_code_for_token(code: str, credentials=None) -> dict:
    """Troca o código OAuth usando a aplicação exata associada à sessão."""
    cfg = _oauth_config(credentials)
    if not cfg["app_id"] or not cfg["app_secret"] or not cfg["redirect_uri"]:
        raise RuntimeError("Configure uma aplicação Meta na aba Configurações > APIs externas.")

    base = f"https://graph.facebook.com/{str(cfg['api_version']).strip('/')}/oauth/access_token"
    try:
        first = requests.get(base, params={
            "client_id": cfg["app_id"],
            "client_secret": cfg["app_secret"],
            "redirect_uri": cfg["redirect_uri"],
            "code": code,
        }, timeout=25)
        first.raise_for_status()
        token_data = first.json()
        short_token = token_data["access_token"]
    except (requests.RequestException, ValueError, KeyError) as exc:
        raise MetaAPIError("Não foi possível concluir a autenticação OAuth com a Meta.") from exc

    try:
        long_response = requests.get(base, params={
            "grant_type": "fb_exchange_token",
            "client_id": cfg["app_id"],
            "client_secret": cfg["app_secret"],
            "fb_exchange_token": short_token,
        }, timeout=25)
        long_response.raise_for_status()
        long_data = long_response.json()
        return long_data if long_data.get("access_token") else token_data
    except (requests.RequestException, ValueError):
        return token_data
