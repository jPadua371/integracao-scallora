from __future__ import annotations

import asyncio

from app.affiliates.base import AffiliateAdapter
from app.affiliates.amazon import AmazonAssociateTagAdapter
from app.affiliates.manual import ManualReferenceAdapter
from app.affiliates.marketplace_config import MarketplaceConfigStore
from app.affiliates.shopee import ShopeeApiAdapter
from app.config import Settings
from app.core.models import ConversionResult, LinkCandidate
from app.storage.database import Database


class AffiliateService:
    """Registro de provedores e fallback manual por marketplace.

    Um conector novo é registrado por marketplace; o pipeline de Telegram não precisa ser alterado.
    """

    def __init__(self, settings: Settings, database: Database) -> None:
        self.settings = settings
        self.database = database
        self.config_store = MarketplaceConfigStore(settings.affiliate_config_path, settings)
        self.marketplace_config: dict[str, dict] = {}
        self.adapters: dict[str, AffiliateAdapter] = {}
        self.manual_adapters: dict[str, ManualReferenceAdapter] = {}
        # Evita rajadas concorrentes se várias mensagens chegarem juntas.
        self._conversion_limit = asyncio.Semaphore(2)
        self.reload_configuration()

    def reload_configuration(self) -> None:
        """Recarrega as regras salvas no painel sem precisar reiniciar o Telegram."""
        self.marketplace_config = self.config_store.load()
        self.adapters.clear()
        shopee = self.marketplace_config.get("shopee", {})
        shopee_api_enabled = shopee.get("mode") == "api_then_manual"
        shopee_app_id = str(shopee.get("app_id") or self.settings.shopee_app_id).strip()
        shopee_secret = str(shopee.get("secret") or self.settings.shopee_secret).strip()
        if (shopee_api_enabled or self.settings.shopee_api_enabled) and shopee_app_id and shopee_secret:
            sub_ids = shopee.get("sub_ids") or self.settings.shopee_sub_ids
            self.register_adapter(ShopeeApiAdapter(shopee_app_id, shopee_secret, tuple(sub_ids)))

        amazon = self.marketplace_config.get("amazon", {})
        if amazon.get("mode") == "tag_then_manual" and amazon.get("tracking_tag"):
            self.register_adapter(AmazonAssociateTagAdapter(str(amazon["tracking_tag"])))

    def register_adapter(self, adapter: AffiliateAdapter) -> None:
        self.adapters[adapter.marketplace] = adapter

    def _manual_adapter(self, marketplace: str) -> ManualReferenceAdapter:
        if marketplace not in self.manual_adapters:
            self.manual_adapters[marketplace] = ManualReferenceAdapter(marketplace, self.database)
        return self.manual_adapters[marketplace]

    async def convert(self, candidate: LinkCandidate) -> ConversionResult:
        async with self._conversion_limit:
            return await self._convert_limited(candidate)

    async def _convert_limited(self, candidate: LinkCandidate) -> ConversionResult:
        # As configurações podem ser alteradas no painel enquanto o bot está conectado.
        self.reload_configuration()
        market_config = self.marketplace_config.get(candidate.marketplace, {"mode": "manual"})
        if market_config.get("mode") == "disabled":
            return ConversionResult(candidate.url, candidate.marketplace, False,
                                    status="CONVERSION_DISABLED",
                                    reason=f"Conversão de {candidate.marketplace} desativada no painel de marketplaces.")

        adapter = self.adapters.get(candidate.marketplace)
        if adapter is not None and market_config.get("mode") not in {"manual", "disabled"}:
            api_result = await adapter.convert(candidate)
            if api_result.success:
                return api_result
            reference_result = await self._manual_adapter(candidate.marketplace).convert(candidate)
            if reference_result.success:
                reference_result.reason = (
                    f"O conversor automático não concluiu ({api_result.status}); "
                    "foi usada a referência manual exata. " + reference_result.reason
                )
                return reference_result
            # Mantém o erro do provedor e explica que não havia fallback válido.
            api_result.reason = (
                f"{api_result.reason} Não existe referência manual válida: {reference_result.reason}"
            )[:900]
            return api_result

        # Marketplaces sem API autorizada/implementada usam apenas referência manual;
        # nenhum ID de afiliado é inventado.
        return await self._manual_adapter(candidate.marketplace).convert(candidate)

    async def convert_all(self, candidates: list[LinkCandidate]) -> list[ConversionResult]:
        results: list[ConversionResult] = []
        for candidate in candidates:
            try:
                results.append(await self.convert(candidate))
            except Exception as exc:
                results.append(ConversionResult(candidate.url, candidate.marketplace, False,
                                                status="CONVERSION_EXCEPTION",
                                                reason=f"Falha isolada ao converter ({type(exc).__name__}); publicação original mantida."))
        return results
