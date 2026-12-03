from __future__ import annotations

import asyncio
import logging
import random
import re
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from asgiref.sync import sync_to_async
from django.conf import settings as django_settings
from django.db import close_old_connections, transaction
from telethon import TelegramClient, events, utils
from telethon.errors import SessionPasswordNeededError

from affiliate_capture.models import (
    AffiliateCaptureSettings, AffiliateCategory, AffiliateConversionLog,
    AffiliateDestination, AffiliateDestinationReceipt, AffiliateProcessedMessage,
    AffiliateRuntimeState, AffiliateSource,
)
from core.publicacao import enviar_telegram_para_destino, editar_telegram_publicado
from .conversion import AffiliateConversionService, ConversionResult
from .link_filter import inspect_message_links
from .templates import ensure_defaults, extract_offer_data, render_offer

logger = logging.getLogger(__name__)

REPLAY_LIMIT_DEFAULT = 100
MAX_URL_MATCHES_PER_SOURCE = 750
BUTTON_FALLBACK_WINDOW = 120
STALE_PROCESSING_MINUTES = 15
MEDIA_ITEM_MAX_BYTES = 10 * 1024 * 1024
MEDIA_TOTAL_MAX_BYTES = 35 * 1024 * 1024


@dataclass
class HistoryGroup:
    event_key: str
    source_chat: str
    messages: list[Any]
    candidates: list[Any]
    timestamp: datetime
    category_id: int


def _run_sync(fn, *args, **kwargs):
    close_old_connections()
    try:
        return fn(*args, **kwargs)
    finally:
        close_old_connections()


async def db_call(fn, *args, **kwargs):
    return await sync_to_async(_run_sync, thread_sensitive=True)(fn, *args, **kwargs)


def event_key_for(chat_id: Any, messages: list[Any]) -> str:
    first = messages[0]
    grouped_id = getattr(first, "grouped_id", None)
    if grouped_id is not None:
        return f"{chat_id}:album:{grouped_id}"
    return f"{chat_id}:message:{getattr(first, 'id', 'unknown')}"


def parse_chat_ref(value: str):
    text = str(value or "").strip()
    if text.lstrip("-").isdigit():
        return int(text)
    if text.startswith(("https://t.me/", "http://t.me/", "https://telegram.me/")):
        from urllib.parse import urlparse
        parts = [part for part in urlparse(text).path.split("/") if part]
        if not parts:
            return text
        # Links privados no formato t.me/c/<id>/<message_id> podem ser resolvidos
        # pelo ID interno apenas quando a conta leitora já tem acesso ao canal.
        if parts[0] == "c" and len(parts) >= 2 and parts[1].isdigit():
            return int(f"-100{parts[1]}")
        # O prefixo /s/ é a visualização web de um canal público, não o username.
        if parts[0] == "s" and len(parts) >= 2:
            return "@" + parts[1]
        # O último segmento de links t.me/<username>/<post_id> é um ID de post.
        slug = parts[0]
        if slug and not slug.startswith(("+", "joinchat")) and re.fullmatch(r"[A-Za-z0-9_]{4,64}", slug):
            return "@" + slug
    return text


def entity_label(entity: Any) -> str:
    return str(getattr(entity, "title", None) or getattr(entity, "username", None) or getattr(entity, "id", "origem"))


def _event_terminal(status: str) -> bool:
    # Falhas parciais de destino permanecem elegíveis para nova tentativa na repescagem.
    return status in {"COMPLETED", "COMPLETED_WITH_WARNINGS", "IGNORED_NO_PRODUCT", "IGNORED_NO_ROUTE"}


class AffiliateCaptureWorker:
    """Worker integrado ao Django: Telethon lê, Bot API do Scallora publica."""

    def __init__(self, owner_id: int):
        self.owner_id = int(owner_id)
        self.owner = None
        self.client = None
        self.loop = None
        self.runtime_state_id = None
        self.settings_data = {}
        self.sources = []
        self.destinations = []
        self.source_routes = {}
        self.categories = {}
        self.conversion_service = None
        self.processing_lock = None
        self.replay_lock = None
        self.last_post_at = 0.0
        self._stopping = False

    def _load_configuration(self):
        from django.contrib.auth import get_user_model
        User = get_user_model()
        owner = User.objects.get(pk=self.owner_id, is_superuser=True)
        cfg = AffiliateCaptureSettings.objects.get(owner=owner)
        ensure_defaults(owner)
        sources = list(AffiliateSource.objects.select_related("category").filter(owner=owner, enabled=True, category__enabled=True))
        destinations = list(AffiliateDestination.objects.filter(owner=owner, enabled=True).prefetch_related("categories"))
        config = {
            "telegram_api_id": int(cfg.telegram_api_id),
            "telegram_api_hash": cfg.telegram_api_hash,
            "telegram_phone": cfg.telegram_phone,
            "session_name": cfg.session_name,
            "conversion_enabled": cfg.conversion_enabled,
            "auto_backfill": cfg.auto_backfill,
            "backfill_limit": max(1, min(int(cfg.backfill_limit or 100), 1000)),
            "delay_mode": cfg.delay_mode,
            "delay_min_seconds": int(cfg.delay_min_seconds),
            "delay_max_seconds": int(cfg.delay_max_seconds),
            "shopee_app_id": cfg.shopee_app_id,
            "shopee_secret": cfg.shopee_secret,
            "shopee_sub_ids": cfg.shopee_sub_ids or [],
            "amazon_tracking_tag": cfg.amazon_tracking_tag,
        }
        if not re.fullmatch(r"\+[1-9]\d{7,14}", config["telegram_phone"]):
            raise ValueError("Telefone do Telegram inválido; use o formato internacional, por exemplo +5511999999999.")
        if config["telegram_api_id"] <= 0 or not re.fullmatch(r"[0-9a-fA-F]{32}", config["telegram_api_hash"]):
            raise ValueError("API ID/API Hash do Telegram inválidos.")
        if not sources:
            raise ValueError("Ative pelo menos uma origem em uma categoria habilitada.")
        if not destinations:
            raise ValueError("Cadastre e ative pelo menos um destino.")
        destination_category_ids = {destination.pk: set(destination.categories.values_list("pk", flat=True)) for destination in destinations}
        for source in sources:
            routed = [d for d in destinations if source.category_id in destination_category_ids[d.pk]]
            if not routed:
                raise ValueError(f"A origem {source.chat_ref} ({source.category.name}) não possui destino associado.")
        telegram_config = __import__("core.models", fromlist=["ConfiguracaoCanal"]).ConfiguracaoCanal.objects.filter(
            owner=owner, canal="TELEGRAM", ativo=True
        ).first()
        if not telegram_config or not telegram_config.token:
            raise ValueError("Configure um bot Telegram ativo em Scallora → Configurações antes de iniciar a captação.")
        return owner, config, sources, destinations

    def _write_runtime(self, **updates):
        state = AffiliateRuntimeState.objects.get(owner_id=self.owner_id)
        for key, value in updates.items():
            setattr(state, key, value)
        state.last_heartbeat = datetime.now(timezone.utc)
        state.save(update_fields=[*updates.keys(), "last_heartbeat", "updated_at"])

    def _log(self, level: str, message: str):
        from affiliate_capture.models import AffiliateCaptureLog
        AffiliateCaptureLog.objects.create(owner_id=self.owner_id, level=level, message=str(message)[:2000])
        old_ids = list(AffiliateCaptureLog.objects.filter(owner_id=self.owner_id).order_by("-pk").values_list("pk", flat=True)[1000:])
        if old_ids:
            AffiliateCaptureLog.objects.filter(pk__in=old_ids).delete()
        getattr(logger, level.lower(), logger.info)("[affiliate_capture:%s] %s", self.owner_id, message)

    async def emit(self, level: str, message: str):
        await db_call(self._log, level, message)

    async def authenticate(self):
        await self.client.connect()
        if await self.client.is_user_authorized():
            await self.emit("SUCCESS", "Sessão Telethon existente autorizada.")
            return
        from telethon import errors
        phone = self.settings_data["telegram_phone"]
        try:
            sent = await self.client.send_code_request(phone)
        except errors.PhoneNumberInvalidError as exc:
            raise RuntimeError("O Telegram rejeitou o telefone. Confira o formato internacional.") from exc
        except errors.FloodWaitError as exc:
            raise RuntimeError(f"Telegram limitou o envio do código. Aguarde {exc.seconds} segundos.") from exc
        await db_call(self._write_runtime, status="WAITING_CODE", auth_kind="CODE", auth_delivery=type(sent.type).__name__, auth_input="")
        await self.emit("INFO", f"Código solicitado ao Telegram; canal de entrega informado: {type(sent.type).__name__}.")
        while True:
            code = await self._wait_auth_input("CODE")
            if code == "__CANCEL__":
                raise RuntimeError("Autenticação cancelada pelo administrador.")
            if code == "__RESEND__":
                sent = await self.client.send_code_request(phone)
                await db_call(self._write_runtime, status="WAITING_CODE", auth_kind="CODE", auth_delivery=type(sent.type).__name__)
                continue
            try:
                await self.client.sign_in(phone=phone, code=code, phone_code_hash=sent.phone_code_hash)
                break
            except errors.PhoneCodeInvalidError:
                await self.emit("WARNING", "Código do Telegram inválido. Solicite novo código ou tente novamente.")
            except errors.PhoneCodeExpiredError:
                sent = await self.client.send_code_request(phone)
                await db_call(self._write_runtime, status="WAITING_CODE", auth_kind="CODE", auth_delivery=type(sent.type).__name__)
                await self.emit("WARNING", "Código expirado; um novo código foi solicitado.")
            except SessionPasswordNeededError:
                await db_call(self._write_runtime, status="WAITING_PASSWORD", auth_kind="PASSWORD", auth_delivery="2FA do Telegram")
                while True:
                    password = await self._wait_auth_input("PASSWORD")
                    if password == "__CANCEL__":
                        raise RuntimeError("Autenticação cancelada pelo administrador.")
                    try:
                        await self.client.sign_in(password=password)
                        break
                    except errors.PasswordHashInvalidError:
                        await self.emit("WARNING", "Senha de verificação em duas etapas incorreta.")
                break
        await db_call(self._write_runtime, status="STARTING", auth_kind="", auth_delivery="", auth_input="")
        await self.emit("SUCCESS", "Autenticação do Telegram concluída.")

    def _consume_auth_input(self):
        state = AffiliateRuntimeState.objects.get(owner_id=self.owner_id)
        value = state.auth_input
        if value:
            state.auth_input = ""
            state.save(update_fields=["auth_input", "updated_at"])
        return value

    async def _wait_auth_input(self, kind: str) -> str:
        await self.emit("INFO", "Aguardando código de autenticação na tela administrativa." if kind == "CODE" else "Aguardando senha de verificação em duas etapas.")
        while True:
            state_data = await db_call(lambda: AffiliateRuntimeState.objects.filter(owner_id=self.owner_id).values("stop_requested", "auth_input").first())
            if not state_data or state_data["stop_requested"]:
                return "__CANCEL__"
            value = await db_call(self._consume_auth_input)
            if value:
                return str(value).strip()
            await asyncio.sleep(1)

    async def run(self):
        self.loop = asyncio.get_running_loop()
        self.processing_lock = asyncio.Lock()
        self.replay_lock = asyncio.Lock()
        self.owner, self.settings_data, self.sources, self.destinations = await db_call(self._load_configuration)
        session_root = Path(getattr(django_settings, "AFFILIATE_CAPTURE_SESSION_DIR", django_settings.BASE_DIR / "private_data" / "affiliate_capture"))
        if not session_root.is_absolute():
            session_root = Path(django_settings.BASE_DIR) / session_root
        session_root.mkdir(parents=True, exist_ok=True)
        try:
            session_root.chmod(0o700)
        except OSError:
            pass
        session_path = session_root / f"telegram_user_{self.owner_id}"
        self.client = TelegramClient(
            str(session_path), self.settings_data["telegram_api_id"], self.settings_data["telegram_api_hash"],
            connection_retries=8, retry_delay=2, request_retries=5, auto_reconnect=True, timeout=20,
        )
        await self.emit("INFO", "Conectando à conta leitora do Telegram...")
        await self.authenticate()

        source_entities = []
        peer_to_source = {}
        source_routes = {}
        for source in self.sources:
            entity = await self.client.get_entity(parse_chat_ref(source.chat_ref))
            peer_id = str(utils.get_peer_id(entity))
            source_entities.append(entity)
            peer_to_source[peer_id] = source
            dests = [destination for destination in self.destinations if source.category_id in set(destination.categories.values_list("pk", flat=True))]
            source_routes[peer_id] = dests
            if source.display_name != entity_label(entity):
                await db_call(lambda s=source, label=entity_label(entity): AffiliateSource.objects.filter(pk=s.pk).update(display_name=label))
        self.source_routes = source_routes
        self.peer_to_source = peer_to_source
        self.entities = source_entities
        await self.emit("SUCCESS", f"Telegram conectado. Monitorando {len(source_entities)} origem(ns) e {len(self.destinations)} destino(s) pelo publicador do Scallora.")

        async def process_group(messages, chat_id):
            if not messages:
                return
            source = self.peer_to_source.get(str(chat_id))
            if source is None:
                return
            ordered = sorted(messages, key=lambda item: int(getattr(item, "id", 0)))
            event_key = event_key_for(chat_id, ordered)
            async with self.processing_lock:
                await self._process_event(source, event_key, str(chat_id), ordered)

        async def on_new_message(event):
            message = event.message
            if getattr(message, "out", False) or getattr(message, "grouped_id", None) is not None:
                return
            await process_group([message], event.chat_id)

        async def on_album(event):
            messages = list(event.messages)
            if messages and all(getattr(item, "out", False) for item in messages):
                return
            await process_group(messages, event.chat_id)

        self.client.add_event_handler(on_album, events.Album(chats=source_entities))
        self.client.add_event_handler(on_new_message, events.NewMessage(chats=source_entities))
        me = await self.client.get_me()
        await db_call(self._write_runtime, status="RUNNING", auth_kind="", auth_delivery="", last_error="", started_at=datetime.now(timezone.utc), stopped_at=None)
        await self.emit("SUCCESS", f"Captura contínua ativa como {getattr(me, 'username', None) or me.id}; origens registradas e rotas carregadas.")

        control_task = asyncio.create_task(self._control_loop())
        try:
            if self.settings_data["auto_backfill"]:
                await self.replay_last_links(self.settings_data["backfill_limit"])
            await self.client.run_until_disconnected()
        finally:
            self._stopping = True
            control_task.cancel()
            try:
                await control_task
            except asyncio.CancelledError:
                pass
            if self.client and self.client.is_connected():
                await self.client.disconnect()

    async def _control_loop(self):
        while not self._stopping and self.client and self.client.is_connected():
            state = await db_call(lambda: AffiliateRuntimeState.objects.filter(owner_id=self.owner_id).values("stop_requested", "replay_requested", "replay_limit").first())
            await db_call(self._write_runtime, last_heartbeat=datetime.now(timezone.utc))
            if not state or state["stop_requested"]:
                self._stopping = True
                await self.emit("INFO", "Solicitação de parada recebida pelo worker.")
                await self.client.disconnect()
                return
            if state["replay_requested"]:
                await db_call(self._write_runtime, replay_requested=False)
                try:
                    await self.replay_last_links(int(state["replay_limit"] or 100))
                except Exception as exc:
                    await self.emit("ERROR", f"Repescagem solicitada falhou: {type(exc).__name__}: {exc}")
            await asyncio.sleep(2)

    async def _process_event(self, source, event_key, source_chat, messages):
        candidates, rejected = inspect_message_links(messages)
        event, claimed = await db_call(self._claim_event, event_key, source_chat, messages)
        if not claimed:
            return
        if not candidates:
            reason = "Nenhum link de produto de marketplace autorizado encontrado."
            await db_call(lambda: AffiliateProcessedMessage.objects.filter(pk=event.pk).update(status="IGNORED_NO_PRODUCT", error=reason))
            if rejected:
                await self.emit("INFO", f"Evento ignorado ({event_key}): {len(rejected)} URL(s) não elegíveis; nenhuma URL de produto reconhecida.")
            return
        if rejected:
            await self.emit("WARNING", f"Evento {event_key}: {len(rejected)} URL(s) secundárias ignoradas; {len(candidates)} link(s) válido(s) serão publicados sem os endereços rejeitados.")
        destinations = self.source_routes.get(source_chat, [])
        if not destinations:
            await db_call(lambda: AffiliateProcessedMessage.objects.filter(pk=event.pk).update(status="IGNORED_NO_ROUTE", error="Categoria sem destino associado."))
            await self.emit("WARNING", f"Sem destino associado à categoria {source.category.name} para {event_key}.")
            return

        base_data = extract_offer_data(messages, candidates, [])
        initial_parts = [base_data["product"]]
        if base_data["price_line"]:
            initial_parts.append(base_data["price_line"])
        if base_data["promotion_line"]:
            initial_parts.append(base_data["promotion_line"])
        initial_parts.extend(candidate.url for candidate in candidates)
        initial_text = "\n".join(part for part in initial_parts if part)
        media_items = await self._download_media(messages)
        delivered = []
        failed = []
        for destination in destinations:
            receipt = await db_call(lambda d=destination: AffiliateDestinationReceipt.objects.filter(event_id=event.pk, destination=d).first())
            if receipt and receipt.status == "SENT" and receipt.message_ids:
                delivered.append((destination, receipt.message_ids))
                continue
            await self._pace_before_post()
            try:
                response_messages = await sync_to_async(enviar_telegram_para_destino, thread_sensitive=True)(
                    self.owner, destination.chat_id, initial_text, media_items
                )
                message_ids = [int(item["message_id"]) for item in response_messages if item and item.get("message_id")]
                if not message_ids:
                    raise RuntimeError("Telegram não retornou message_id para o destino.")
                await db_call(self._save_receipt, event.pk, destination.pk, message_ids, "SENT", "")
                delivered.append((destination, message_ids))
            except Exception as exc:
                error = f"{type(exc).__name__}: {str(exc)[:500]}"
                await db_call(self._save_receipt, event.pk, destination.pk, [], "FAILED", error)
                failed.append(f"{destination.name}: {error}")
                await self.emit("ERROR", f"Falha ao publicar {event_key} em {destination.name}: {error}")

        if not delivered:
            await db_call(lambda: AffiliateProcessedMessage.objects.filter(pk=event.pk).update(status="FAILED_RELAY", error="; ".join(failed)))
            return

        if self.settings_data["conversion_enabled"]:
            service = AffiliateConversionService(self.owner_id, self.settings_data)
            results = await service.convert_all(candidates)
        else:
            results = [ConversionResult(c.url, c.marketplace, False, status="CONVERSION_DISABLED", reason="Conversão desativada; link original publicado.") for c in candidates]
        await db_call(self._save_conversion_logs, event.pk, source_chat, results)

        offer_text = await db_call(render_offer, self.owner, source.category, messages, candidates, results)
        has_media = bool(media_items)
        for destination, message_ids in delivered:
            try:
                # Se a mensagem inicial excedeu o limite de legenda, o sender do Scallora
                # publicou a mídia sem legenda e enviou o texto como mensagem separada.
                # Nesse caso, edite a mensagem textual (último ID), não a mídia sem legenda.
                target_id = message_ids[0]
                target_has_media = has_media
                if has_media and len(initial_text) > 1024 and len(message_ids) > 1:
                    target_id = message_ids[-1]
                    target_has_media = False
                if target_has_media and len(offer_text) > 1024:
                    # Uma legenda excederia o limite do Telegram; preserve o post original
                    # e publique a versão completa como texto separado.
                    await sync_to_async(enviar_telegram_para_destino, thread_sensitive=True)(
                        self.owner, destination.chat_id, offer_text, []
                    )
                    applied = True
                else:
                    applied = await sync_to_async(editar_telegram_publicado, thread_sensitive=True)(
                        self.owner, destination.chat_id, target_id, offer_text, has_media=target_has_media
                    )
                if not applied:
                    await self.emit("WARNING", f"Post {event_key} publicado em {destination.name}, mas não foi possível aplicar o template; a mensagem básica com links originais continua disponível.")
            except Exception as exc:
                await self.emit("WARNING", f"Falha ao aplicar template em {destination.name} para {event_key}: {type(exc).__name__}: {exc}")

        # Não finalize eventos parcialmente entregues: a próxima repescagem pode reenviar
        # somente os destinos com recibo FAILED, mantendo os destinos já atendidos intactos.
        if failed:
            status = "PARTIAL_DESTINATION_FAILURE"
        elif any(not result.success for result in results):
            status = "COMPLETED_WITH_WARNINGS"
        else:
            status = "COMPLETED"
        error_text = "; ".join(failed)
        await db_call(lambda: AffiliateProcessedMessage.objects.filter(pk=event.pk).update(status=status, error=error_text))
        successes = sum(1 for result in results if result.success)
        await self.emit("SUCCESS", f"Oferta publicada ({event_key}): {len(candidates)} link(s), {successes} convertido(s), {len(delivered)}/{len(destinations)} destino(s) receberam.")

    def _claim_event(self, event_key, source_chat, messages):
        ids = [int(getattr(item, "id", 0)) for item in messages]
        with transaction.atomic():
            event, created = AffiliateProcessedMessage.objects.select_for_update().get_or_create(
                owner_id=self.owner_id, event_key=event_key,
                defaults={"source_chat": source_chat, "message_ids": ids, "status": "PROCESSING"},
            )
            if created:
                return event, True
            if _event_terminal(event.status):
                return event, False
            if event.status == "PROCESSING" and event.updated_at and event.updated_at > datetime.now(timezone.utc) - timedelta(minutes=STALE_PROCESSING_MINUTES):
                return event, False
            event.status = "PROCESSING"
            event.error = ""
            event.message_ids = ids
            event.save(update_fields=["status", "error", "message_ids", "updated_at"])
            return event, True

    def _save_receipt(self, event_id, destination_id, message_ids, status, error):
        AffiliateDestinationReceipt.objects.update_or_create(
            event_id=event_id, destination_id=destination_id,
            defaults={"message_ids": message_ids, "status": status, "error": error},
        )

    def _save_conversion_logs(self, event_id, source_chat, results):
        AffiliateConversionLog.objects.filter(owner_id=self.owner_id, event_id=event_id).delete()
        for result in results:
            AffiliateConversionLog.objects.create(
                owner_id=self.owner_id, event_id=event_id, source_chat=source_chat,
                marketplace=result.marketplace, original_url=result.original_url,
                affiliate_url=result.affiliate_url or "", success=result.success,
                status=result.status, reason=result.reason,
            )

    async def _download_media(self, messages):
        items = []
        total = 0
        for message in messages:
            if getattr(message, "media", None) is None and getattr(message, "photo", None) is None:
                continue
            size = getattr(getattr(message, "file", None), "size", None)
            if size and (size > MEDIA_ITEM_MAX_BYTES or total + size > MEDIA_TOTAL_MAX_BYTES):
                await self.emit("WARNING", f"Mídia da mensagem {getattr(message, 'id', '?')} excede o limite local de transferência; a oferta será enviada em texto.")
                continue
            try:
                content = await self.client.download_media(message, file=bytes)
                if not content or not isinstance(content, (bytes, bytearray)):
                    continue
                if len(content) > MEDIA_ITEM_MAX_BYTES or total + len(content) > MEDIA_TOTAL_MAX_BYTES:
                    continue
                file_info = getattr(message, "file", None)
                mime = getattr(file_info, "mime_type", None) or ("image/jpeg" if getattr(message, "photo", None) else "application/octet-stream")
                filename = getattr(file_info, "name", None) or f"telegram_{getattr(message, 'id', len(items))}"
                items.append({"filename": filename, "content": bytes(content), "mime_type": mime})
                total += len(content)
                if len(items) >= 10:
                    break
            except Exception as exc:
                await self.emit("WARNING", f"Não foi possível baixar mídia da origem ({type(exc).__name__}); a oferta seguirá em texto.")
        return items

    async def _pace_before_post(self):
        if self.settings_data["delay_mode"] != "random":
            return
        now = time.monotonic()
        if self.last_post_at:
            minimum = max(1, int(self.settings_data["delay_min_seconds"]))
            maximum = max(minimum, int(self.settings_data["delay_max_seconds"]))
            await asyncio.sleep(random.uniform(minimum, maximum))
        self.last_post_at = time.monotonic()

    async def replay_last_links(self, limit=100):
        if self.replay_lock.locked():
            await self.emit("WARNING", "Já existe uma repescagem em andamento; solicitação duplicada ignorada.")
            return
        async with self.replay_lock:
            limit = max(1, min(int(limit), 1000))
            await self.emit("INFO", f"Iniciando repescagem dos últimos {limit} links nas origens configuradas. Busca Telegram filtrada por mensagens com URL; sem varredura cega de 10 mil posts.")
            groups = []
            for index, entity in enumerate(self.entities, 1):
                source_id = str(utils.get_peer_id(entity))
                source = self.peer_to_source[source_id]
                try:
                    collected, url_messages, button_messages = await self._collect_source_history(entity, source, limit)
                    groups.extend(collected)
                    links_found = sum(len(group.candidates) for group in collected)
                    await self.emit("INFO", f"Histórico {index}/{len(self.entities)} — {entity_label(entity)}: {url_messages} mensagens com URL consultadas, {button_messages} mensagens recentes verificadas por botões, {links_found} link(s) de produto elegíveis.")
                except Exception as exc:
                    await self.emit("ERROR", f"Falha ao consultar histórico de {entity_label(entity)}: {type(exc).__name__}: {exc}")
            selected = select_latest_links(groups, limit)
            selected_links = sum(len(group.candidates) for group in selected)
            await self.emit("INFO", f"Seleção global concluída: {selected_links} link(s) em {len(selected)} mensagem(ns)/álbum(ns). Publicação em ordem cronológica; eventos já entregues serão ignorados.")
            for group in selected:
                async with self.processing_lock:
                    source = self.peer_to_source.get(group.source_chat)
                    if source:
                        await self._process_event(source, group.event_key, group.source_chat, group.messages)
            await self.emit("SUCCESS", f"Repescagem concluída. A captura contínua permanece ativa para novas mensagens.")

    async def _collect_source_history(self, entity, source, target_links):
        """Pesquisa URL no servidor Telegram e usa uma janela pequena para botões.

        `InputMessagesFilterUrl` faz messages.Search no servidor; a contagem não corresponde
        à leitura de todos os posts do canal. A janela adicional limita a recuperação de
        mensagens cujo único link esteja em botão de URL.
        """
        from telethon.tl.types import InputMessagesFilterUrl
        by_key = {}
        scanned_url = 0
        found = 0
        expanded_albums = set()

        def add_group(messages):
            nonlocal found
            if not messages:
                return
            ordered = sorted(messages, key=lambda item: int(getattr(item, "id", 0)))
            candidates, _rejected = inspect_message_links(ordered)
            if not candidates:
                return
            key = event_key_for(utils.get_peer_id(entity), ordered)
            dates = [getattr(item, "date", None) for item in ordered]
            valid_dates = [d for d in dates if isinstance(d, datetime)]
            timestamp = max(valid_dates) if valid_dates else datetime.min.replace(tzinfo=timezone.utc)
            existing = by_key.get(key)
            if existing:
                merged = {item.url: item for item in existing.candidates}
                merged.update({item.url: item for item in candidates})
                combined_messages = {int(item.id): item for item in existing.messages}
                combined_messages.update({int(item.id): item for item in ordered})
                existing.messages = sorted(combined_messages.values(), key=lambda item: int(item.id))
                existing.candidates = list(merged.values())
            else:
                by_key[key] = HistoryGroup(key, str(utils.get_peer_id(entity)), ordered, candidates, timestamp, source.category_id)
            found = sum(len(group.candidates) for group in by_key.values())

        # Busca filtrada no servidor e expande cada álbum somente uma vez para recuperar
        # todas as mídias, inclusive as que não carregam a legenda/URL.
        url_scan_limit = min(MAX_URL_MATCHES_PER_SOURCE, max(100, int(target_links) * 5))
        async for message in self.client.iter_messages(entity, filter=InputMessagesFilterUrl, limit=url_scan_limit):
            scanned_url += 1
            grouped_id = getattr(message, "grouped_id", None)
            if grouped_id is None:
                add_group([message])
            elif grouped_id not in expanded_albums:
                expanded_albums.add(grouped_id)
                low = max(1, int(message.id) - 10)
                high = int(message.id) + 11
                try:
                    nearby = await self.client.get_messages(entity, ids=list(range(low, high)))
                    album_messages = [item for item in nearby if item and getattr(item, "grouped_id", None) == grouped_id]
                except Exception:
                    album_messages = [message]
                add_group(album_messages or [message])
            if found >= target_links:
                break

        button_scanned = 0
        # Só consulta os posts mais recentes para botões se a busca principal ainda não
        # encontrou links suficientes. Isso evita uma segunda leitura desnecessária.
        if found < target_links:
            async for message in self.client.iter_messages(entity, limit=BUTTON_FALLBACK_WINDOW):
                button_scanned += 1
                if getattr(message, "grouped_id", None) is not None:
                    continue
                if not getattr(getattr(message, "reply_markup", None), "rows", None):
                    continue
                add_group([message])
        ordered_groups = sorted(by_key.values(), key=lambda group: group.timestamp, reverse=True)
        return ordered_groups, scanned_url, button_scanned


def select_latest_links(groups: list[HistoryGroup], limit: int) -> list[HistoryGroup]:
    occurrences = []
    for group in groups:
        for idx, candidate in enumerate(group.candidates):
            dt = group.timestamp
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            occurrences.append((dt.timestamp(), group, idx))
    occurrences.sort(key=lambda item: item[0], reverse=True)
    chosen = occurrences[:limit]
    keys = {item[1].event_key for item in chosen}
    selected = [group for group in groups if group.event_key in keys]
    return sorted(selected, key=lambda group: group.timestamp)
