from __future__ import annotations

import logging
from typing import Any, Protocol

from app.core.models import ConversionResult, ProcessingResult
from app.links.extractor import inspect_message_links
from app.storage.database import Database

logger = logging.getLogger(__name__)


class RelayProtocol(Protocol):
    async def forward(self, messages: list[Any], source_chat: str | None = None) -> list[Any]: ...
    async def apply_offer(self, text: str, *, link_urls: list[str] | None = None,
                          has_media: bool = False) -> bool: ...


class AffiliateServiceProtocol(Protocol):
    async def convert_all(self, candidates: list[Any]) -> list[ConversionResult]: ...


class MessagePipeline:
    """Orquestra a garantia principal: encaminha a origem antes de tentar converter."""

    def __init__(self, relay: RelayProtocol, affiliate_service: AffiliateServiceProtocol,
                 database: Database, conversion_enabled: bool = True,
                 offer_template_service: Any | None = None, category: str = "acessorios") -> None:
        self.relay = relay
        self.affiliate_service = affiliate_service
        self.database = database
        self.conversion_enabled = conversion_enabled
        self.offer_template_service = offer_template_service
        self.category = category

    async def process(
        self, event_key: str, source_chat: str, messages: list[Any], *,
        candidate_override: list[Any] | None = None,
    ) -> ProcessingResult:
        if not messages:
            return ProcessingResult(event_key=event_key, forwarded=False, error="Evento sem mensagens.")

        detected_candidates, rejected_urls = inspect_message_links(messages)
        if candidate_override is None:
            candidates = detected_candidates
        else:
            detected_by_url = {candidate.url: candidate.marketplace for candidate in detected_candidates}
            candidates = [
                candidate for candidate in candidate_override
                if detected_by_url.get(candidate.url) == candidate.marketplace
            ]
        ids = [int(getattr(message, "id", 0)) for message in messages]
        if not self.database.claim_event(event_key, source_chat, ids):
            logger.info("Evento duplicado ignorado: %s", event_key)
            return ProcessingResult(event_key=event_key, forwarded=False, error="Evento já processado.")

        # A mensagem só pode seguir quando tem pelo menos um link direto de produto
        # e nenhuma URL não autorizada (encurtador, domínio externo ou página genérica).
        if rejected_urls or not candidates:
            reason = (
                "Mensagem bloqueada pelo filtro de URLs: " + ", ".join(rejected_urls[:5])
                if rejected_urls else "Mensagem sem link HTTPS direto de produto de marketplace permitido."
            )
            self.database.update_event(event_key, "IGNORED_BY_PRODUCT_URL_FILTER", error=reason[:900])
            logger.info("Mensagem filtrada e não republicada (%s): %s", event_key, reason)
            return ProcessingResult(event_key=event_key, forwarded=False, error=reason)

        # ETAPA 1 — encaminhar a mensagem original sem esperar APIs de afiliados.
        try:
            if hasattr(self.relay, "set_event_key"):
                self.relay.set_event_key(event_key)
            destination_messages = await self.relay.forward(messages, source_chat=source_chat)
            destination_ids = [int(getattr(message, "id", 0)) for message in destination_messages
                               if getattr(message, "id", None) is not None]
            self.database.update_event(event_key, "FORWARDED", destination_ids=destination_ids)
        except Exception as exc:
            message = f"{type(exc).__name__}: {str(exc)[:500]}"
            self.database.update_event(event_key, "FAILED_RELAY", error=message)
            logger.exception("Falha ao republicar evento %s", event_key)
            return ProcessingResult(event_key=event_key, forwarded=False, error=message)

        # ETAPA 2 — detectar e converter. Falhas nesta etapa nunca desfazem o encaminhamento.
        if self.conversion_enabled:
            try:
                results = await self.affiliate_service.convert_all(candidates)
            except Exception as exc:
                # Uma falha global/desconhecida no adaptador também vira aviso por link.
                # O encaminhamento original já foi concluído e permanece no destino.
                logger.exception("Falha inesperada no serviço de conversão para %s", event_key)
                results = [
                    ConversionResult(candidate.url, candidate.marketplace, False,
                                     status="CONVERSION_SERVICE_ERROR",
                                     reason=f"Serviço de conversão indisponível ({type(exc).__name__}); link original mantido.")
                    for candidate in candidates
                ]
        else:
            results = [
                ConversionResult(candidate.url, candidate.marketplace, False,
                                 status="CONVERSION_DISABLED",
                                 reason="A conversão de afiliados está desativada nas configurações.")
                for candidate in candidates
            ]

        # Garante um resultado por link, inclusive se um adaptador defeituoso retornar lista incompleta.
        by_url = {result.original_url: result for result in results}
        results = [
            by_url.get(candidate.url) or ConversionResult(
                candidate.url, candidate.marketplace, False, status="MISSING_RESULT",
                reason="O conversor não retornou resultado para este link; o original foi mantido.",
            )
            for candidate in candidates
        ]

        # Persiste todos os resultados para a nova aba administrativa de conversões.
        # Nenhum aviso de sucesso/falha é enviado ao chat de destino.
        for result in results:
            self.database.add_conversion(event_key, result)

        offer_applied = False
        offer_error: str | None = None
        if self.offer_template_service is not None and hasattr(self.relay, "apply_offer"):
            try:
                cached_offer = self.database.get_event_offer(event_key)
                if cached_offer:
                    offer_text = str(cached_offer["offer_text"])
                    offer_links = list(cached_offer["link_urls"])
                else:
                    offer_text = self.offer_template_service.render(
                        self.category, messages, candidates, results
                    )
                    offer_links = []
                    result_by_url = {item.original_url: item for item in results}
                    for candidate in candidates:
                        converted = result_by_url.get(candidate.url)
                        url = converted.affiliate_url if converted and converted.success and converted.affiliate_url else candidate.url
                        if url and url not in offer_links:
                            offer_links.append(url)
                    self.database.save_event_offer(event_key, offer_text, offer_links)
                first_message = messages[0]
                has_media = bool(
                    getattr(first_message, "media", None) is not None
                    or getattr(first_message, "photo", None) is not None
                )
                offer_applied = await self.relay.apply_offer(
                    offer_text, link_urls=offer_links, has_media=has_media
                )
                if not offer_applied:
                    offer_error = "A mensagem original foi encaminhada, mas não foi possível aplicar o template."
            except Exception as exc:
                logger.exception("Falha ao formatar/aplicar template do evento %s", event_key)
                offer_error = f"Falha ao aplicar template: {type(exc).__name__}: {str(exc)[:400]}"

        error_message = offer_error
        if getattr(self.relay, "partial_failures", None):
            status = "PARTIAL_DESTINATION_FAILURE"
            relay_error = "Falha em destino(s): " + " | ".join(self.relay.partial_failures)
            error_message = f"{relay_error}; {offer_error}" if offer_error else relay_error
        elif all(item.success for item in results):
            status = "COMPLETED_CONVERTED"
        elif any(item.success for item in results):
            status = "COMPLETED_PARTIAL_CONVERSION"
        else:
            status = "FORWARDED_WITH_CONVERSION_WARNINGS"
        if offer_error and not getattr(self.relay, "partial_failures", None):
            status = "FORWARDED_TEMPLATE_FAILED"
        self.database.update_event(event_key, status, error=error_message)
        return ProcessingResult(event_key=event_key, forwarded=True,
                                conversion_results=results, notice_sent=False,
                                offer_applied=offer_applied, error=offer_error)


