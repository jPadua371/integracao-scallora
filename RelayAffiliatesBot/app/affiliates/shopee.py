from __future__ import annotations

import hashlib
import json
import time

import httpx

from app.core.models import ConversionResult, LinkCandidate
from app.links.catalog import identify_marketplace


class ShopeeApiAdapter:
    marketplace = "shopee"
    endpoint = "https://open-api.affiliate.shopee.com.br/graphql"

    def __init__(self, app_id: str, secret: str, sub_ids: tuple[str, ...] = ()) -> None:
        self.app_id = app_id.strip()
        self.secret = secret.strip()
        self.sub_ids = tuple(item[:50] for item in sub_ids[:5] if item.strip())

    async def convert(self, candidate: LinkCandidate) -> ConversionResult:
        if not (self.app_id and self.secret):
            return ConversionResult(candidate.url, self.marketplace, False,
                                    status="NOT_CONFIGURED", reason="Credenciais da API Shopee ausentes.")

        # O formato segue a autenticação SHA256 e a mutation generateShortLink já utilizada
        # pelo BlueBot original. O acesso efetivo depende da liberação da API na conta.
        quoted_url = json.dumps(candidate.url, ensure_ascii=False)
        sub_ids = ""
        if self.sub_ids:
            quoted_sub_ids = ", ".join(json.dumps(item, ensure_ascii=False) for item in self.sub_ids)
            sub_ids = f" subIds: [{quoted_sub_ids}]"
        mutation = (
            "mutation { generateShortLink(input: { originUrl: "
            f"{quoted_url}{sub_ids}"
            " }) { shortLink } }"
        )
        body = json.dumps({"query": mutation}, ensure_ascii=False, separators=(",", ":"))
        timestamp = str(int(time.time()))
        signature = hashlib.sha256((self.app_id + timestamp + body + self.secret).encode("utf-8")).hexdigest()
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"SHA256 Credential={self.app_id}, Timestamp={timestamp}, Signature={signature}",
        }

        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(20.0)) as client:
                response = await client.post(self.endpoint, content=body.encode("utf-8"), headers=headers)
            try:
                data = response.json()
            except ValueError:
                data = {}
            if response.status_code != 200:
                return ConversionResult(candidate.url, self.marketplace, False, status="API_ERROR",
                                        reason=f"Shopee respondeu HTTP {response.status_code}.")
            if data.get("errors"):
                details = "; ".join(str(item.get("message", "erro GraphQL")) for item in data["errors"][:2])
                return ConversionResult(candidate.url, self.marketplace, False, status="API_ERROR",
                                        reason=f"API Shopee recusou a conversão: {details[:240]}")
            short_link = (((data.get("data") or {}).get("generateShortLink") or {}).get("shortLink"))
            if not short_link or identify_marketplace(short_link) != "shopee":
                return ConversionResult(candidate.url, self.marketplace, False, status="INVALID_RESPONSE",
                                        reason="A API Shopee não devolveu um link curto reconhecido da Shopee.")
            return ConversionResult(candidate.url, self.marketplace, True, short_link,
                                    status="CONVERTED", reason="Link devolvido pela API de afiliados Shopee.")
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            return ConversionResult(candidate.url, self.marketplace, False, status="NETWORK_ERROR",
                                    reason=f"Falha de conexão com a API Shopee ({type(exc).__name__}).")
        except Exception as exc:  # protege o pipeline; a republicação já terá ocorrido
            return ConversionResult(candidate.url, self.marketplace, False, status="UNEXPECTED_ERROR",
                                    reason=f"Erro inesperado na integração Shopee ({type(exc).__name__}).")
