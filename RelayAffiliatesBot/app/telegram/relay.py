from __future__ import annotations

import json
import logging
import mimetypes
import asyncio
from types import SimpleNamespace
from typing import Any, Protocol, Callable

import httpx

logger = logging.getLogger(__name__)


class TelegramClientProtocol(Protocol):
    async def forward_messages(self, entity: Any, messages: Any, **kwargs: Any) -> Any: ...
    async def send_message(self, entity: Any, message: str, **kwargs: Any) -> Any: ...


class TelegramRelay:
    """Publicador via sessão de usuário Telethon."""

    def __init__(self, client: TelegramClientProtocol, destination: Any) -> None:
        self.client = client
        self.destination = destination

    async def forward(self, messages: list[Any], source_chat: str | None = None) -> list[Any]:
        kwargs: dict[str, Any] = {}
        if len(messages) > 1:
            group_ids = {getattr(message, "grouped_id", None) for message in messages}
            if len(group_ids) == 1 and None not in group_ids:
                kwargs["as_album"] = True
        forwarded = await self.client.forward_messages(self.destination, messages, **kwargs)
        if forwarded is None:
            return []
        sent = list(forwarded) if isinstance(forwarded, (list, tuple)) else [forwarded]
        return sent

    async def apply_offer(self, message_id: int, text: str, *, link_urls: list[str] | None = None,
                          has_media: bool = False) -> bool:
        """Substitui o texto/legenda do post encaminhado pelo template da oferta."""
        try:
            # Telethon escolhe editar texto ou legenda conforme o tipo da mensagem.
            kwargs: dict[str, Any] = {"link_preview": False}
            urls = list(dict.fromkeys(link_urls or []))[:8]
            if urls:
                try:
                    from telethon import Button
                    kwargs["buttons"] = [[
                        Button.url("Abrir produto" if len(urls) == 1 else f"Produto {index + 1}", url)
                        for index, url in enumerate(urls)
                    ]]
                except ImportError:
                    logger.warning("Telethon Button indisponível; o link permanece no texto do template.")
            await self.client.edit_message(self.destination, message_id, text, **kwargs)
            return True
        except Exception as exc:
            if _is_flood_wait(exc):
                raise
            logger.exception("Não foi possível aplicar o template no destino via Telethon.")
            return False

    async def send_notice(self, text: str, reply_to: int | None = None) -> bool:
        try:
            kwargs: dict[str, Any] = {"link_preview": False}
            if reply_to is not None:
                kwargs["reply_to"] = reply_to
            await self.client.send_message(self.destination, text, **kwargs)
            return True
        except Exception as exc:
            if _is_flood_wait(exc):
                raise
            if reply_to is not None:
                try:
                    await self.client.send_message(self.destination, text, link_preview=False)
                    return True
                except Exception as fallback_exc:
                    if _is_flood_wait(fallback_exc):
                        raise
                    logger.exception("Não foi possível publicar o aviso de conversão no destino.")
                    return False
            logger.exception("Não foi possível publicar o aviso de conversão no destino.")
            return False


class BotApiClient:
    """Cliente HTTP assíncrono da Telegram Bot API."""

    def __init__(self, token: str, http: httpx.AsyncClient | None = None) -> None:
        self.token = token
        self.base_url = f"https://api.telegram.org/bot{token}"
        self.http = http or httpx.AsyncClient(timeout=httpx.Timeout(35.0, connect=15.0))
        self._owns_http = http is None

    async def call(
        self,
        method: str,
        data: dict[str, Any] | None = None,
        files: dict[str, Any] | None = None,
    ) -> Any:
        endpoint = f"{self.base_url}/{method}"
        # A Bot API pode responder HTTP 429 com parameters.retry_after. Esperamos
        # exatamente o prazo informado pelo Telegram; nunca tentamos reduzir/burlar o limite.
        for attempt in range(5):
            if files:
                response = await self.http.post(endpoint, data=data or {}, files=files)
            else:
                response = await self.http.post(endpoint, json=data or {})
            try:
                payload = response.json()
            except ValueError:
                response.raise_for_status()
                raise RuntimeError(f"Telegram Bot API {method}: resposta JSON inválida.")
            if response.status_code == 429 or payload.get("error_code") == 429:
                retry_after = (payload.get("parameters") or {}).get("retry_after")
                if retry_after is not None and attempt < 4:
                    await asyncio.sleep(max(1, float(retry_after)))
                    continue
            response.raise_for_status()
            if not payload.get("ok"):
                description = str(payload.get("description") or "erro não especificado")
                retry_after = (payload.get("parameters") or {}).get("retry_after")
                if retry_after is not None:
                    description += f" (retry_after={retry_after}s)"
                raise RuntimeError(f"Telegram Bot API {method}: {description}")
            return payload.get("result")
        raise RuntimeError(f"Telegram Bot API {method}: limite 429 persistiu após tentativas com espera respeitada.")

    async def get_me(self) -> dict[str, Any]:
        return await self.call("getMe")

    async def close(self) -> None:
        if self._owns_http:
            await self.http.aclose()


class BotApiRelay:
    """Publica como bot; tenta copyMessages e, se o bot não puder ler a origem,
    reenvia o conteúdo obtido pela sessão Telethon da conta leitora.

    A sessão de usuário continua sendo usada exclusivamente para observar e baixar
    o conteúdo das origens. A publicação final é enviada pelo bot; resultados de
    conversão são mantidos no histórico administrativo e não geram mensagens extras.
    """

    def __init__(self, bot: BotApiClient, destination: str, source_client: Any) -> None:
        self.bot = bot
        self.destination = destination
        self.source_client = source_client

    async def forward(self, messages: list[Any], source_chat: str | None = None) -> list[Any]:
        if not messages:
            return []
        messages = sorted(messages, key=lambda message: int(getattr(message, "id", 0)))
        ids = [int(getattr(message, "id")) for message in messages]
        if source_chat:
            try:
                result = await self.bot.call(
                    "copyMessages",
                    {"chat_id": self.destination, "from_chat_id": _api_chat_id(source_chat),
                     "message_ids": ids},
                )
                copied = [SimpleNamespace(id=int(item["message_id"])) for item in result or []]
                if copied:
                    return copied
                raise RuntimeError("Bot API não retornou mensagens copiadas.")
            except Exception as exc:
                logger.info(
                    "Bot não conseguiu copiar diretamente a origem %s (%s); tentando republicação pelo conteúdo.",
                    source_chat, exc,
                )
        return await self._upload_original(messages)

    async def _upload_original(self, messages: list[Any]) -> list[Any]:
        for message in messages:
            if getattr(message, "noforwards", False) or getattr(message, "has_protected_content", False):
                raise RuntimeError("Mensagem protegida contra cópia pelo Telegram; não será contornada.")

        if len(messages) > 1 and all(_has_media(message) for message in messages):
            try:
                return await self._send_media_group(messages)
            except Exception as exc:
                logger.warning("Falha ao enviar álbum como grupo (%s); tentando mensagem por mensagem.", exc)

        sent: list[Any] = []
        for message in messages:
            sent.extend(await self._send_one(message))
        return sent

    async def _send_media_group(self, messages: list[Any]) -> list[Any]:
        if len(messages) > 10:
            sent: list[Any] = []
            for start in range(0, len(messages), 10):
                chunk = messages[start:start + 10]
                if len(chunk) == 1:
                    sent.extend(await self._send_one(chunk[0]))
                else:
                    sent.extend(await self._send_media_group(chunk))
            return sent

        descriptors: list[dict[str, Any]] = []
        files: dict[str, tuple[str, bytes, str]] = {}
        for index, message in enumerate(messages):
            content = await self._download(message)
            if not content:
                raise RuntimeError("Não foi possível baixar uma mídia do álbum pela sessão leitora.")
            media_type, mime_type, filename = _media_details(message)
            attach_name = f"media{index}"
            descriptor: dict[str, Any] = {"type": media_type, "media": f"attach://{attach_name}"}
            caption = _message_html(message)
            if caption and len(caption) <= 1024:
                descriptor["caption"] = caption
                descriptor["parse_mode"] = "HTML"
            descriptors.append(descriptor)
            files[attach_name] = (filename, content, mime_type)

        result = await self.bot.call(
            "sendMediaGroup",
            {"chat_id": _api_chat_id(self.destination), "media": json.dumps(descriptors, ensure_ascii=False)},
            files=files,
        )
        sent = [SimpleNamespace(id=int(item["message_id"])) for item in result or []]
        # A Bot API caption is limited to 1024 characters; do not silently truncate it.
        for message in messages:
            caption = _message_html(message)
            if len(caption) > 1024:
                sent.append(await self._send_text(caption))
        return sent

    async def _send_one(self, message: Any) -> list[Any]:
        text = _message_html(message)
        if _has_media(message):
            content = await self._download(message)
            if not content:
                if text:
                    return [await self._send_text(text)]
                raise RuntimeError(f"Não foi possível baixar a mídia da mensagem {getattr(message, 'id', '?')}.")
            media_type, mime_type, filename = _media_details(message)
            method = {"photo": "sendPhoto", "video": "sendVideo", "audio": "sendAudio"}.get(
                media_type, "sendDocument"
            )
            field_name = {"sendPhoto": "photo", "sendVideo": "video", "sendAudio": "audio"}.get(
                method, "document"
            )
            data: dict[str, Any] = {"chat_id": _api_chat_id(self.destination)}
            if text and len(_strip_html(text)) <= 1024:
                data["caption"] = text
                data["parse_mode"] = "HTML"
            try:
                result = await self.bot.call(
                    method, data,
                    files={field_name: (filename, content, mime_type)},
                )
                sent = [SimpleNamespace(id=int(result["message_id"]))]
            except Exception:
                if not text or "caption" not in data:
                    raise
                # HTML/caption incompatível: publica a mídia sem legenda e envia o texto separado.
                data.pop("caption", None)
                data.pop("parse_mode", None)
                result = await self.bot.call(
                    method, data,
                    files={field_name: (filename, content, mime_type)},
                )
                sent = [SimpleNamespace(id=int(result["message_id"]))]
                sent.append(await self._send_text(text))
            if text and len(text) > 1024 and len(sent) == 1:
                sent.append(await self._send_text(text))
            return sent
        if text:
            return [await self._send_text(text)]
        raise RuntimeError(f"Mensagem {getattr(message, 'id', '?')} não possui conteúdo republicável.")

    async def _send_text(self, text: str) -> Any:
        # Nunca corta silenciosamente texto original. A API valida o limite após
        # interpretar entidades HTML; em caso de HTML incompatível, tenta texto puro.
        data: dict[str, Any] = {
            "chat_id": _api_chat_id(self.destination),
            "text": text,
            "disable_web_page_preview": True,
        }
        if "<" in text and ">" in text:
            data["parse_mode"] = "HTML"
        try:
            result = await self.bot.call("sendMessage", data)
        except Exception:
            data.pop("parse_mode", None)
            data["text"] = _strip_html(text)
            result = await self.bot.call("sendMessage", data)
        return SimpleNamespace(id=int(result["message_id"]))

    async def _download(self, message: Any) -> bytes | None:
        try:
            data = await self.source_client.download_media(message, file=bytes)
            if isinstance(data, bytes):
                return data
            if isinstance(data, bytearray):
                return bytes(data)
            return None
        except Exception:
            logger.exception("Não foi possível baixar a mídia da mensagem %s.", getattr(message, "id", "?"))
            return None

    async def apply_offer(self, message_id: int, text: str, *, link_urls: list[str] | None = None,
                          has_media: bool = False) -> bool:
        method = "editMessageCaption" if has_media else "editMessageText"
        data: dict[str, Any] = {
            "chat_id": _api_chat_id(self.destination),
            "message_id": int(message_id),
            "caption" if has_media else "text": text,
            "disable_web_page_preview": True,
        }
        if has_media:
            data.pop("disable_web_page_preview", None)
        urls = list(dict.fromkeys(link_urls or []))[:8]
        if urls:
            data["reply_markup"] = {
                "inline_keyboard": [[
                    {"text": "Abrir produto" if len(urls) == 1 else f"Produto {index + 1}", "url": url}
                    for index, url in enumerate(urls)
                ]]
            }
        if has_media and len(text) > 1024:
            logger.warning("Template maior que o limite de legenda Bot API; mantendo a mensagem encaminhada sem edição.")
            return False
        if not has_media and len(text) > 4096:
            logger.warning("Template maior que o limite de texto Bot API; mantendo a mensagem encaminhada sem edição.")
            return False
        try:
            await self.bot.call(method, data)
            return True
        except Exception:
            logger.exception("Não foi possível aplicar o template via Bot API no destino %s.", self.destination)
            return False

    async def send_notice(self, text: str, reply_to: int | None = None) -> bool:
        data: dict[str, Any] = {
            "chat_id": _api_chat_id(self.destination),
            "text": text,
            "disable_web_page_preview": True,
        }
        if reply_to is not None:
            data["reply_to_message_id"] = reply_to
        try:
            await self.bot.call("sendMessage", data)
            return True
        except Exception:
            if reply_to is not None:
                data.pop("reply_to_message_id", None)
                try:
                    await self.bot.call("sendMessage", data)
                    return True
                except Exception:
                    logger.exception("Bot não conseguiu enviar aviso ao destino %s.", self.destination)
                    return False
            logger.exception("Bot não conseguiu enviar aviso ao destino %s.", self.destination)
            return False


class RoutedTelegramRelay:
    """Fan-out com controle por destino; falhas parciais podem ser retomadas sem duplicar sucessos."""

    def __init__(self, relays: dict[str, Any], database: Any | None = None, pacer: Any | None = None) -> None:
        self.relays = relays
        self.database = database
        self.pacer = pacer
        self.event_key: str | None = None
        self.delivered: dict[str, list[Any]] = {}
        self.newly_delivered: dict[str, list[Any]] = {}
        self.partial_failures: list[str] = []

    def set_event_key(self, event_key: str) -> None:
        self.event_key = event_key

    async def forward(self, messages: list[Any], source_chat: str | None = None) -> list[Any]:
        all_sent: list[Any] = []
        self.delivered.clear()
        self.newly_delivered.clear()
        self.partial_failures.clear()
        previously_delivered = (
            self.database.list_delivered_destinations(self.event_key)
            if self.database is not None and self.event_key else {}
        )

        for destination, relay in self.relays.items():
            if destination in previously_delivered:
                remembered = [SimpleNamespace(id=message_id) for message_id in previously_delivered[destination]]
                self.delivered[destination] = remembered
                all_sent.extend(remembered)
                continue
            try:
                if self.pacer is not None:
                    await self.pacer.before_post()
                sent = await _with_flood_wait(lambda: relay.forward(messages, source_chat=source_chat))
                if not sent:
                    raise RuntimeError("o Telegram não retornou recibo de publicação")
                sent = list(sent)
                self.delivered[destination] = sent
                self.newly_delivered[destination] = sent
                all_sent.extend(sent)
                if self.database is not None and self.event_key:
                    ids = [int(getattr(message, "id", 0)) for message in sent if getattr(message, "id", None) is not None]
                    self.database.mark_destination_delivered(self.event_key, destination, ids)
            except Exception as exc:
                failure = f"{destination}: {type(exc).__name__}: {str(exc)[:250]}"
                self.partial_failures.append(failure)
                logger.exception("Falha ao republicar em %s", destination)
        if not self.delivered:
            raise RuntimeError("Nenhum destino recebeu a mensagem. " + " | ".join(self.partial_failures))
        return all_sent

    async def apply_offer(self, text: str, *, link_urls: list[str] | None = None,
                          has_media: bool = False) -> bool:
        outcomes: list[bool] = []
        for destination, relay in self.relays.items():
            sent = self.delivered.get(destination)
            if not sent:
                continue
            message_id = int(getattr(sent[0], "id", 0))
            if not message_id:
                outcomes.append(False)
                continue
            try:
                if isinstance(relay, BotApiRelay):
                    applied = await _with_flood_wait(
                        lambda: relay.apply_offer(message_id, text, link_urls=link_urls, has_media=has_media)
                    )
                elif hasattr(relay, "apply_offer"):
                    # ID explícito permite reaplicar em destinos já entregues em uma tentativa parcial.
                    applied = await _with_flood_wait(
                        lambda: relay.apply_offer(message_id, text, link_urls=link_urls, has_media=has_media)
                    )
                else:
                    applied = False
                outcomes.append(bool(applied))
            except Exception:
                # A falha ao editar o template não desfaz a entrega original nem é
                # contabilizada como falha de roteamento; o post original permanece.
                logger.exception("Falha ao aplicar template em %s", destination)
                outcomes.append(False)
        return all(outcomes) if outcomes else False

    async def send_notice(self, text: str, reply_to: int | None = None) -> bool:
        outcomes: list[bool] = []
        for destination, relay in self.relays.items():
            sent = self.newly_delivered.get(destination)
            if not sent:
                continue
            local_reply_to = int(getattr(sent[0], "id", 0)) or None
            try:
                if self.pacer is not None:
                    await self.pacer.before_post()
                outcomes.append(await _with_flood_wait(lambda: relay.send_notice(text, reply_to=local_reply_to)))
            except Exception as exc:
                failure = f"{destination} (aviso): {type(exc).__name__}: {str(exc)[:250]}"
                self.partial_failures.append(failure)
                logger.exception("Falha ao enviar aviso de conversão para %s", destination)
                outcomes.append(False)
        # Em uma retomada na qual nenhuma nova entrega era necessária, não há aviso a reenviar.
        return all(outcomes) if outcomes else True


def _api_chat_id(value: str | int) -> str | int:
    text = str(value).strip()
    return int(text) if text.lstrip("-").isdigit() else text


def _has_media(message: Any) -> bool:
    return getattr(message, "media", None) is not None or getattr(message, "photo", None) is not None


def _media_details(message: Any) -> tuple[str, str, str]:
    file_info = getattr(message, "file", None)
    mime_type = getattr(file_info, "mime_type", None) or "application/octet-stream"
    filename = getattr(file_info, "name", None) or f"telegram_{getattr(message, 'id', 'media')}"
    if getattr(message, "photo", None) is not None or mime_type in {"image/jpeg", "image/png"}:
        media_type = "photo"
        mime_type = mime_type if mime_type in {"image/jpeg", "image/png"} else "image/jpeg"
        if not filename.lower().endswith((".jpg", ".jpeg", ".png")):
            filename += ".jpg"
    elif mime_type.startswith("video/"):
        media_type = "video"
    elif mime_type.startswith("audio/"):
        media_type = "audio"
    else:
        media_type = "document"
    if mime_type == "application/octet-stream":
        guessed, _ = mimetypes.guess_type(filename)
        mime_type = guessed or mime_type
    return media_type, mime_type, filename


def _message_html(message: Any) -> str:
    value = getattr(message, "text_html", None)
    if isinstance(value, str) and value:
        return value
    return str(getattr(message, "message", "") or "")


def _strip_html(value: str) -> str:
    import re
    from html import unescape

    return unescape(re.sub(r"<[^>]+>", "", value))


def _is_flood_wait(exc: Exception) -> bool:
    return "floodwait" in type(exc).__name__.lower() and getattr(exc, "seconds", None) is not None


async def _with_flood_wait(operation: Callable[[], Any], max_retries: int = 5) -> Any:
    """Repete operações Telethon somente após aguardar o FLOOD_WAIT exato informado."""
    for attempt in range(max_retries + 1):
        try:
            return await operation()
        except Exception as exc:
            seconds = getattr(exc, "seconds", None)
            if not _is_flood_wait(exc) or seconds is None or attempt >= max_retries:
                raise
            await asyncio.sleep(max(1, float(seconds)))
    raise RuntimeError("O Telegram manteve o limite de flood após as esperas obrigatórias.")
