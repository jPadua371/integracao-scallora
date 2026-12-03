from __future__ import annotations

import asyncio
import hashlib
import json
import re
import time
from dataclasses import dataclass
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import httpx
from asgiref.sync import sync_to_async
from django.db import close_old_connections

from affiliate_capture.models import AffiliateReference
from .keys import product_key
from .link_filter import identify_marketplace


@dataclass
class ConversionResult:
    original_url: str
    marketplace: str
    success: bool
    affiliate_url: str = ""
    status: str = "NOT_CONVERTED"
    reason: str = ""


def _reference_lookup(owner_id: int, marketplace: str, url: str):
    key = product_key(marketplace, url)
    return AffiliateReference.objects.filter(owner_id=owner_id, marketplace=marketplace, product_key=key).first()


class AffiliateConversionService:
    """Conversores oficiais disponíveis + fallback por associação manual exata."""

    SHOPEE_ENDPOINT = "https://open-api.affiliate.shopee.com.br/graphql"

    def __init__(self, owner_id: int, settings_data: dict):
        self.owner_id = owner_id
        self.settings = settings_data
        self.semaphore = asyncio.Semaphore(2)

    async def convert_all(self, candidates):
        return await asyncio.gather(*(self.convert(item) for item in candidates))

    async def convert(self, candidate):
        async with self.semaphore:
            try:
                result = await self._convert(candidate)
            except Exception as exc:
                result = ConversionResult(candidate.url, candidate.marketplace, False,
                                          status="CONVERSION_EXCEPTION",
                                          reason=f"Falha isolada no conversor ({type(exc).__name__}); link original preservado.")
            return result

    async def _convert(self, candidate):
        marketplace = candidate.marketplace
        if marketplace == "shopee":
            app_id = str(self.settings.get("shopee_app_id") or "").strip()
            secret = str(self.settings.get("shopee_secret") or "").strip()
            if app_id and secret:
                result = await self._convert_shopee(candidate, app_id, secret)
                if result.success:
                    return result
                manual = await self._convert_manual(candidate)
                if manual.success:
                    return manual
                return result
        if marketplace == "amazon":
            tag = str(self.settings.get("amazon_tracking_tag") or "").strip()
            if tag:
                result = self._convert_amazon(candidate, tag)
                if result.success:
                    return result
                manual = await self._convert_manual(candidate)
                if manual.success:
                    return manual
                return result
        return await self._convert_manual(candidate)

    async def _convert_shopee(self, candidate, app_id, secret):
        sub_ids = [str(value)[:50] for value in (self.settings.get("shopee_sub_ids") or []) if str(value).strip()][:5]
        sub_ids_query = ""
        if sub_ids:
            sub_ids_query = " subIds: [" + ", ".join(json.dumps(value) for value in sub_ids) + "]"
        mutation = (
            "mutation { generateShortLink(input: { originUrl: " + json.dumps(candidate.url)
            + sub_ids_query + " }) { shortLink } }"
        )
        body = json.dumps({"query": mutation}, separators=(",", ":"), ensure_ascii=False)
        timestamp = str(int(time.time()))
        signature = hashlib.sha256((app_id + timestamp + body + secret).encode()).hexdigest()
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"SHA256 Credential={app_id}, Timestamp={timestamp}, Signature={signature}",
        }
        try:
            async with httpx.AsyncClient(timeout=20) as client:
                response = await client.post(self.SHOPEE_ENDPOINT, content=body.encode(), headers=headers)
            data = response.json() if response.content else {}
            if response.status_code != 200:
                return ConversionResult(candidate.url, "shopee", False, status="API_ERROR", reason=f"Shopee HTTP {response.status_code}.")
            if data.get("errors"):
                message = "; ".join(str(item.get("message", "GraphQL error")) for item in data["errors"][:2])
                return ConversionResult(candidate.url, "shopee", False, status="API_ERROR", reason=f"Shopee recusou a conversão: {message[:250]}")
            short_link = (((data.get("data") or {}).get("generateShortLink") or {}).get("shortLink"))
            if not short_link or identify_marketplace(short_link) != "shopee":
                return ConversionResult(candidate.url, "shopee", False, status="INVALID_RESPONSE", reason="A API não retornou link reconhecido da Shopee.")
            return ConversionResult(candidate.url, "shopee", True, short_link, "CONVERTED", "Link gerado pela API de afiliados Shopee.")
        except httpx.TimeoutException:
            return ConversionResult(candidate.url, "shopee", False, status="TIMEOUT", reason="Tempo esgotado na API Shopee; link original preservado.")
        except httpx.HTTPError as exc:
            return ConversionResult(candidate.url, "shopee", False, status="NETWORK_ERROR", reason=f"Falha de rede Shopee ({type(exc).__name__}); link original preservado.")

    def _convert_amazon(self, candidate, tag):
        parts = urlsplit(candidate.url)
        host = (parts.hostname or "").lower().removeprefix("www.")
        if host in {"link.amazon", "amzn.to", "a.co"}:
            return ConversionResult(candidate.url, "amazon", False, status="SHORT_URL_UNRESOLVED",
                                    reason="Link curto oficial Amazon aceito para publicação, mas não contém ASIN diretamente; é necessário associar o link afiliado pronto ou informar a URL direta do produto.")
        key = product_key("amazon", candidate.url)
        if not key.startswith("ASIN:"):
            return ConversionResult(candidate.url, "amazon", False, status="ASIN_NOT_FOUND", reason="URL Amazon sem ASIN reconhecível; link original preservado.")
        if host not in {"amazon.com.br", "amazon.com"}:
            return ConversionResult(candidate.url, "amazon", False, status="REGION_NOT_SUPPORTED", reason="Aplicação automática da Tracking ID habilitada para Amazon Brasil e Amazon.com.")
        query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k.lower() != "tag"]
        query.append(("tag", tag))
        converted = urlunsplit((parts.scheme or "https", parts.netloc, parts.path, urlencode(query), parts.fragment))
        return ConversionResult(candidate.url, "amazon", True, converted, "TAG_APPLIED", "Tracking ID aplicada à URL direta. Confirme a atribuição no verificador/relatórios Amazon.")

    async def _convert_manual(self, candidate):
        def lookup():
            close_old_connections()
            ref = _reference_lookup(self.owner_id, candidate.marketplace, candidate.url)
            if ref is None:
                return None
            return ref.affiliate_url
        affiliate_url = await sync_to_async(lookup, thread_sensitive=True)()
        if not affiliate_url:
            return ConversionResult(candidate.url, candidate.marketplace, False, status="REFERENCE_NOT_FOUND",
                                    reason="Sem conversor automático habilitado nem referência manual exata; link original publicado.")
        if identify_marketplace(affiliate_url) != candidate.marketplace:
            return ConversionResult(candidate.url, candidate.marketplace, False, status="INVALID_REFERENCE",
                                    reason="A referência cadastrada não pertence ao mesmo marketplace; link original publicado.")
        return ConversionResult(candidate.url, candidate.marketplace, True, affiliate_url, "REFERENCE_MATCH",
                                "Referência manual exata cadastrada pelo administrador.")
