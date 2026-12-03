from __future__ import annotations

import asyncio
import getpass
import logging
from collections.abc import Callable
from concurrent.futures import Future
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from app.affiliates.service import AffiliateService
from app.config import Settings
from app.core.backfill import HistoryGroup, select_latest_links
from app.core.models import ProcessingResult
from app.core.pipeline import MessagePipeline
from app.core.pacing import DeliveryPacer, PostingPaceConfig, PostingPaceStore
from app.messaging.templates import OfferTemplateService, TemplateStore
from app.links.extractor import inspect_message_links
from app.routing import RoutingConfig, RoutingConfigStore
from app.storage.database import Database
from app.telegram.relay import BotApiClient, BotApiRelay, RoutedTelegramRelay, TelegramRelay
from app.telegram.auth import AuthenticationCancelled, authorize_user

logger = logging.getLogger(__name__)

DEFAULT_REPLAY_LIMIT = 100
MAX_HISTORY_MESSAGES_PER_SOURCE = 10_000


@dataclass
class ReplaySummary:
    links_selected: int = 0
    messages_scanned: int = 0
    groups_republished: int = 0
    links_republished: int = 0
    groups_already_processed: int = 0
    links_already_processed: int = 0
    groups_failed: int = 0
    links_failed: int = 0
    source_count: int = 0
    source_failures: list[str] = field(default_factory=list)

    def as_text(self) -> str:
        return (
            f"Links selecionados: {self.links_selected}\n"
            f"Mensagens/álbuns republicados: {self.groups_republished}\n"
            f"Links encaminhados para conversão: {self.links_republished}\n"
            f"Mensagens já processadas ignoradas: {self.groups_already_processed}\n"
            f"Links ignorados por já terem sido processados: {self.links_already_processed}\n"
            f"Falhas de republicação: {self.groups_failed}\n"
            f"Links afetados por falhas: {self.links_failed}\n"
            f"Origens com falha na leitura do histórico: {len(self.source_failures)}\n"
            f"Mensagens históricas examinadas: {self.messages_scanned}"
        )


class TelegramRuntime:
    """Leitor Telethon com roteamento origem->destinos e publicador configurável."""

    def __init__(
        self,
        settings: Settings,
        status_callback: Callable[[str], None] | None = None,
        *,
        interactive_auth: bool = False,
    ) -> None:
        self.settings = settings
        self.database = Database(settings.database_path)
        self.routing_store = RoutingConfigStore(settings.routing_config_path)
        self.routing: RoutingConfig | None = None
        self.status_callback = status_callback or (lambda _message: None)
        self.loop: asyncio.AbstractEventLoop | None = None
        self.client: Any | None = None
        self.bot_api: BotApiClient | None = None
        self.source_entities: list[Any] = []
        self.destination_relays: dict[str, Any] = {}
        self.source_destinations: dict[str, tuple[str, ...]] = {}
        self.source_categories: dict[str, str] = {}
        self.affiliate_service: AffiliateService | None = None
        self.template_store = TemplateStore(settings.templates_path)
        self.offer_template_service = OfferTemplateService(self.template_store, self.database)
        # Compatibilidade com testes e usos que injetam pipeline único.
        self.pipeline: MessagePipeline | None = None
        self._ready = False
        self._processing_lock: asyncio.Lock | None = None
        self._replay_lock: asyncio.Lock | None = None
        self._auth_pending: asyncio.Future[str] | None = None
        self._interactive_auth = interactive_auth
        self.pacing_store = PostingPaceStore(settings.posting_preferences_path)
        try:
            self.pacing_config = self.pacing_store.load()
        except Exception:
            logger.exception("Configuração de intervalo inválida; usando intervalo recomendado de 5 a 17 segundos.")
            self.pacing_config = PostingPaceConfig()
        self.pacer = DeliveryPacer(self.pacing_config)

    def reload_templates(self) -> None:
        """Recarrega os templates salvos no painel sem reiniciar o monitor Telegram."""
        self.template_store = TemplateStore(self.settings.templates_path)
        self.offer_template_service = OfferTemplateService(self.template_store, self.database)
        self._emit("Templates de ofertas atualizados; serão usados nas próximas publicações.")

    def update_pacing(self, config: PostingPaceConfig, *, persist: bool = True) -> None:
        config.validate()
        if persist:
            self.pacing_store.save(config)
        self.pacing_config = config
        self.pacer.update(config)
        self._emit_pacing_status()

    def _emit_pacing_status(self) -> None:
        if self.pacing_config.mode == "random":
            self._emit(
                f"Intervalo de publicação: aleatório entre {self.pacing_config.minimum_seconds:g} "
                f"e {self.pacing_config.maximum_seconds:g} segundos."
            )
        else:
            self._emit(
                "Intervalo manual desativado: sem espera configurada. Os limites/FloodWait do Telegram "
                "continuam sendo respeitados automaticamente."
            )

    @property
    def is_ready(self) -> bool:
        return self._ready

    def _emit(self, message: str) -> None:
        logger.info(message)
        try:
            self.status_callback(message)
        except Exception:
            logger.exception("Falha ao notificar a interface administrativa.")

    def request_replay_last_links(self, limit: int = DEFAULT_REPLAY_LIMIT) -> Future[ReplaySummary]:
        if not self._ready or self.loop is None:
            raise RuntimeError("O Telegram ainda não está conectado. Aguarde o status CONECTADO.")
        return asyncio.run_coroutine_threadsafe(self.replay_last_links(limit), self.loop)

    def request_stop(self) -> Future[None] | None:
        if self.loop is None or self.client is None or not self.loop.is_running():
            return None
        return asyncio.run_coroutine_threadsafe(self._disconnect(), self.loop)

    def submit_auth_input(self, value: str) -> bool:
        """Entrega código/senha digitados no painel à thread/event loop do Telethon."""
        future = self._auth_pending
        loop = self.loop
        if future is None or loop is None or future.done() or not loop.is_running():
            return False

        def complete() -> None:
            if not future.done():
                future.set_result(value)

        loop.call_soon_threadsafe(complete)
        return True

    async def _request_auth_input(self, kind: str) -> str:
        if not self._interactive_auth:
            prompt = "Código recebido no Telegram: " if kind == "CODE" else "Senha de verificação em duas etapas: "
            if kind == "PASSWORD":
                return await asyncio.to_thread(getpass.getpass, prompt)
            return await asyncio.to_thread(input, prompt)

        assert self.loop is not None
        future: asyncio.Future[str] = self.loop.create_future()
        self._auth_pending = future
        self._emit(f"AUTH_INPUT_REQUIRED:{kind}")
        try:
            return await asyncio.wait_for(future, timeout=600)
        except asyncio.TimeoutError as exc:
            raise RuntimeError(
                "O tempo para informar o código/senha do Telegram expirou. Reinicie a conexão para solicitar outro código."
            ) from exc
        finally:
            if self._auth_pending is future:
                self._auth_pending = None

    async def _disconnect(self) -> None:
        if self._auth_pending is not None and not self._auth_pending.done():
            self._auth_pending.set_result("__CANCEL__")
        if self.client is not None:
            try:
                await self.client.disconnect()
            except Exception:
                logger.exception("Falha ao desconectar o cliente Telegram.")

    async def run(self) -> None:
        self.loop = asyncio.get_running_loop()
        self._processing_lock = asyncio.Lock()
        self._replay_lock = asyncio.Lock()
        try:
            from telethon import TelegramClient, events, utils
        except ImportError as exc:
            raise RuntimeError(
                "Telethon não está instalado. Execute install.bat ou pip install -r requirements.txt."
            ) from exc

        self.routing = self.routing_store.load(self.settings)
        route_errors = self.routing.validate()
        if route_errors:
            raise RuntimeError("Configuração de canais inválida:\n- " + "\n- ".join(route_errors))

        self.settings.telegram_session_path.parent.mkdir(parents=True, exist_ok=True)
        client = TelegramClient(
            str(self.settings.telegram_session_path),
            self.settings.telegram_api_id,
            self.settings.telegram_api_hash,
        )
        self.client = client

        self._emit("Conectando à conta leitora do Telegram. A captura ao vivo será ativada após autenticação...")
        try:
            await authorize_user(
                client,
                self.settings.telegram_phone,
                self._request_auth_input,
                self._emit,
            )
        except AuthenticationCancelled:
            await client.disconnect()
            raise RuntimeError("Autenticação Telegram cancelada pelo operador.")
        if not await client.is_user_authorized():
            await client.disconnect()
            raise RuntimeError("A conta leitora Telegram não foi autorizada.")

        source_entities: list[Any] = []
        self.source_destinations.clear()
        for source_ref in self.routing.sources:
            try:
                entity = await client.get_entity(_parse_chat_reference(source_ref))
                source_entities.append(entity)
                peer_id = str(utils.get_peer_id(entity))
                self.source_destinations[peer_id] = self.routing.routes[source_ref]
                self.source_categories[peer_id] = self.routing.category_for_source(source_ref)
            except Exception as exc:
                await client.disconnect()
                raise RuntimeError(f"Origem inválida ou inacessível ({source_ref}): {exc}") from exc

        self.destination_relays.clear()
        if self.routing.publisher_mode == "user":
            for destination_ref in self.routing.destinations:
                try:
                    destination = await client.get_entity(_parse_chat_reference(destination_ref))
                except Exception as exc:
                    await client.disconnect()
                    raise RuntimeError(
                        f"Não foi possível resolver o destino {destination_ref} pela conta leitora: {exc}"
                    ) from exc
                self.destination_relays[destination_ref] = TelegramRelay(client, destination)
            publisher_label = "conta pessoal (Telethon)"
        else:
            self.bot_api = BotApiClient(self.routing.bot_token)
            try:
                bot_identity = await self.bot_api.get_me()
            except Exception as exc:
                await client.disconnect()
                await self.bot_api.close()
                self.bot_api = None
                raise RuntimeError(f"Token/conta do bot inválido ou indisponível: {exc}") from exc
            for destination_ref in self.routing.destinations:
                self.destination_relays[destination_ref] = BotApiRelay(
                    self.bot_api, destination_ref, source_client=client
                )
            username = bot_identity.get("username") or bot_identity.get("id") or "bot"
            publisher_label = f"Bot API (@{username})"

        self.source_entities = source_entities
        self.affiliate_service = AffiliateService(self.settings, self.database)

        async def process_group(messages: list[Any], chat_id: Any) -> ProcessingResult | None:
            if not messages:
                return None
            event_key = _event_key(chat_id, messages)
            pipeline = self._pipeline_for_source(str(chat_id))
            if pipeline is None:
                self._emit(f"Mensagem ignorada: nenhuma rota configurada para a origem {chat_id}.")
                return None
            assert self._processing_lock is not None
            async with self._processing_lock:
                result = await pipeline.process(event_key, str(chat_id), messages)
            if result.forwarded:
                self._emit(
                    f"Mensagem publicada: {event_key} | links detectados: {len(result.conversion_results)}"
                )
                if getattr(pipeline.relay, "partial_failures", None):
                    self._emit("FALHA PARCIAL DE DESTINO: " + " | ".join(pipeline.relay.partial_failures))
            elif result.error and result.error != "Evento já processado.":
                self._emit(f"Falha no evento {event_key}: {result.error}")
            return result

        async def on_new_message(event: Any) -> None:
            message = event.message
            if getattr(message, "out", False):
                return
            if getattr(message, "grouped_id", None) is not None:
                return
            await process_group([message], event.chat_id)

        async def on_album(event: Any) -> None:
            album_messages = list(event.messages)
            if album_messages and all(getattr(message, "out", False) for message in album_messages):
                return
            await process_group(album_messages, event.chat_id)

        client.add_event_handler(on_album, events.Album(chats=source_entities))
        client.add_event_handler(on_new_message, events.NewMessage(chats=source_entities))

        me = await client.get_me()
        identity = getattr(me, "username", None) or getattr(me, "id", "conta")
        self._ready = True
        self._emit(
            f"CONECTADO como leitor {identity}. Monitorando {len(source_entities)} origem(ns); "
            f"publicador: {publisher_label}."
        )
        self._emit(self._routing_summary())
        self._emit("Mensagens novas são capturadas e roteadas automaticamente; repescagem continua disponível.")
        self._emit_pacing_status()
        try:
            await client.run_until_disconnected()
        finally:
            self._ready = False
            self._emit("Conexão Telegram encerrada; captura ao vivo e repescagem estão pausadas.")
            if self.bot_api is not None:
                await self.bot_api.close()
                self.bot_api = None
            await client.disconnect()

    def _routing_summary(self) -> str:
        if self.routing is None:
            return "Nenhuma configuração de roteamento carregada."
        lines = ["Relações origem -> destino(s):"]
        for source, destinations in self.routing.routes.items():
            lines.append(f"  {source} -> {', '.join(destinations)}")
        return "\n".join(lines)

    def _pipeline_for_source(self, source_chat: str) -> MessagePipeline | None:
        if self.routing is None or self.affiliate_service is None:
            return self.pipeline
        destinations = self.source_destinations.get(str(source_chat), ())
        if not destinations:
            return self.pipeline
        relays = {
            destination: self.destination_relays[destination]
            for destination in destinations
            if destination in self.destination_relays
        }
        if not relays:
            return None
        return MessagePipeline(
            RoutedTelegramRelay(relays, database=self.database, pacer=self.pacer),
            self.affiliate_service,
            self.database,
            conversion_enabled=self.settings.conversion_enabled,
            offer_template_service=self.offer_template_service,
            category=self.source_categories.get(str(source_chat), "acessorios"),
        )

    async def replay_last_links(self, limit: int = DEFAULT_REPLAY_LIMIT) -> ReplaySummary:
        """Busca histórico das origens e republica até N links ainda não processados."""
        if not self._ready or self.client is None or (self.affiliate_service is None and self.pipeline is None):
            raise RuntimeError("O Telegram não está conectado.")
        if not 1 <= limit <= 1000:
            raise ValueError("O limite da repescagem deve ficar entre 1 e 1000 links.")
        if self._replay_lock is None or self._processing_lock is None:
            raise RuntimeError("O runtime ainda não está inicializado.")
        if self._replay_lock.locked():
            raise RuntimeError("Já existe uma repescagem em andamento.")

        async with self._replay_lock:
            summary = ReplaySummary(source_count=len(self.source_entities))
            groups: list[HistoryGroup] = []
            self._emit(f"Iniciando repescagem dos últimos {limit} links nas origens configuradas...")
            try:
                from telethon import utils
            except ImportError as exc:
                raise RuntimeError("Telethon não está disponível para consultar o histórico.") from exc

            for index, entity in enumerate(self.source_entities, start=1):
                chat_id = utils.get_peer_id(entity)
                source_label = _entity_label(entity)
                self._emit(f"Consultando histórico {index}/{len(self.source_entities)}: {source_label}")
                try:
                    source_groups, scanned = await self._collect_source_history(
                        entity=entity,
                        chat_id=chat_id,
                        target_links=limit,
                        scan_limit=MAX_HISTORY_MESSAGES_PER_SOURCE,
                    )
                except Exception as exc:
                    failure = f"{source_label}: {type(exc).__name__}: {str(exc)[:300]}"
                    summary.source_failures.append(failure)
                    self._emit(f"Não foi possível ler o histórico de {source_label}: {failure}")
                    continue
                groups.extend(source_groups)
                summary.messages_scanned += scanned
                self._emit(
                    f"Histórico examinado: {source_label} | mensagens: {scanned} | "
                    f"links encontrados: {sum(len(group.candidates) for group in source_groups)}"
                )

            selected = select_latest_links(groups, limit=limit)
            summary.links_selected = sum(len(item.candidates) for item in selected)
            self._emit(
                f"Seleção concluída: {summary.links_selected} link(s) nos {len(selected)} evento(s). "
                "Iniciando publicação em ordem cronológica..."
            )

            for item in selected:
                group = item.group
                selected_count = len(item.candidates)
                existing_status = self.database.event_status(group.event_key)
                if existing_status is not None and existing_status not in {"FAILED_RELAY", "PARTIAL_DESTINATION_FAILURE"}:
                    summary.groups_already_processed += 1
                    summary.links_already_processed += selected_count
                    continue

                pipeline = self._pipeline_for_source(group.source_chat)
                if pipeline is None:
                    summary.groups_failed += 1
                    summary.links_failed += selected_count
                    self._emit(f"Sem rota para evento histórico {group.event_key}.")
                    continue

                async with self._processing_lock:
                    result = await pipeline.process(
                        group.event_key,
                        group.source_chat,
                        group.messages,
                        candidate_override=item.candidates,
                    )
                if result.forwarded:
                    summary.groups_republished += 1
                    summary.links_republished += selected_count
                elif result.error == "Evento já processado.":
                    summary.groups_already_processed += 1
                    summary.links_already_processed += selected_count
                else:
                    summary.groups_failed += 1
                    summary.links_failed += selected_count
                    self._emit(f"Falha na repescagem {group.event_key}: {result.error or 'erro desconhecido'}")

            self._emit("Repescagem finalizada.\n" + summary.as_text())
            return summary

    async def _collect_source_history(
        self,
        *,
        entity: Any,
        chat_id: int,
        target_links: int,
        scan_limit: int,
    ) -> tuple[list[HistoryGroup], int]:
        groups: list[HistoryGroup] = []
        scanned = 0
        found_links = 0
        current_album_id: int | None = None
        current_album: list[Any] = []

        def add_group(messages: list[Any]) -> None:
            nonlocal found_links
            if not messages or all(getattr(message, "out", False) for message in messages):
                return
            ordered = sorted(messages, key=lambda message: int(getattr(message, "id", 0)))
            candidates, rejected_urls = inspect_message_links(ordered)
            if not candidates or rejected_urls:
                return
            event_key = _event_key(chat_id, ordered)
            dates = [getattr(message, "date", None) for message in ordered]
            valid_dates = [value for value in dates if isinstance(value, datetime)]
            timestamp = max(valid_dates) if valid_dates else datetime.min.replace(tzinfo=timezone.utc)
            groups.append(
                HistoryGroup(
                    event_key=event_key,
                    source_chat=str(chat_id),
                    messages=ordered,
                    candidates=candidates,
                    timestamp=timestamp,
                )
            )
            found_links += len(candidates)

        async for message in self.client.iter_messages(entity, limit=scan_limit):
            scanned += 1
            grouped_id = getattr(message, "grouped_id", None)
            if grouped_id is None:
                if current_album:
                    add_group(current_album)
                    current_album = []
                    current_album_id = None
                    if found_links >= target_links:
                        break
                add_group([message])
                if found_links >= target_links:
                    break
                continue

            if current_album and grouped_id != current_album_id:
                add_group(current_album)
                current_album = []
                current_album_id = None
                if found_links >= target_links:
                    break
            if not current_album:
                current_album_id = grouped_id
            current_album.append(message)

        if current_album:
            add_group(current_album)
        return groups, scanned


def _event_key(chat_id: Any, messages: list[Any]) -> str:
    first = messages[0]
    grouped_id = getattr(first, "grouped_id", None)
    if grouped_id is not None:
        return f"{chat_id}:album:{grouped_id}"
    return f"{chat_id}:message:{getattr(first, 'id', 'unknown')}"


def _parse_chat_reference(value: str) -> str | int:
    text = value.strip()
    if text.startswith("https://t.me/"):
        text = "@" + text.rstrip("/").split("/")[-1]
    if text.lstrip("-").isdigit():
        return int(text)
    return text


def _entity_label(entity: Any) -> str:
    return str(
        getattr(entity, "title", None)
        or getattr(entity, "username", None)
        or getattr(entity, "id", "origem")
    )
