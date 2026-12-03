from __future__ import annotations

import asyncio
import sys
from datetime import datetime, timedelta, timezone
from types import ModuleType, SimpleNamespace

import pytest

from app.config import Settings
from app.core.models import ConversionResult
from app.core.pipeline import MessagePipeline
from app.storage.database import Database
from app.telegram.runtime import TelegramRuntime


class FakeHistoryClient:
    def __init__(self, messages):
        self.messages = messages

    async def iter_messages(self, entity, limit):
        for message in self.messages[:limit]:
            yield message


class FakeRelay:
    def __init__(self, fail_first: bool = False):
        self.forwarded = []
        self.notices = []
        self.fail_first = fail_first

    async def forward(self, messages, source_chat=None):
        if self.fail_first:
            self.fail_first = False
            raise RuntimeError("Telegram temporariamente indisponível")
        self.forwarded.append([message.id for message in messages])
        return [SimpleNamespace(id=900 + len(self.forwarded))]

    async def send_notice(self, text, reply_to=None):
        self.notices.append((text, reply_to))
        return True


class FakeAffiliateService:
    async def convert_all(self, candidates):
        return [
            ConversionResult(candidate.url, candidate.marketplace, False,
                             status="REFERENCE_NOT_FOUND", reason="Sem referência")
            for candidate in candidates
        ]


def make_settings(tmp_path):
    return Settings(
        telegram_api_id=123,
        telegram_api_hash="a" * 32,
        telegram_phone="+5511999999999",
        source_chats=("@source",),
        destination_chat="@destination",
        telegram_session_path=tmp_path / "session",
        database_path=tmp_path / "history.sqlite3",
        admin_password_path=tmp_path / "admin_password.json",
        conversion_enabled=True,
        affiliate_sub_id="test",
        shopee_api_enabled=False,
        shopee_app_id="",
        shopee_secret="",
        shopee_sub_ids=(),
    )


def install_fake_telethon_utils(monkeypatch):
    fake_module = ModuleType("telethon")
    fake_module.utils = SimpleNamespace(get_peer_id=lambda entity: entity.id)
    monkeypatch.setitem(sys.modules, "telethon", fake_module)


def make_message(message_id: int, seconds_ago: int, url: str | None, grouped_id=None):
    body = url or "mensagem sem link de marketplace"
    return SimpleNamespace(
        id=message_id,
        grouped_id=grouped_id,
        message=body,
        entities=[],
        reply_markup=None,
        out=False,
        date=datetime.now(timezone.utc) - timedelta(seconds=seconds_ago),
    )


@pytest.mark.asyncio
async def test_replay_collects_album_as_one_event_and_skips_already_processed(tmp_path, monkeypatch):
    install_fake_telethon_utils(monkeypatch)
    settings = make_settings(tmp_path)
    db = Database(settings.database_path)
    relay = FakeRelay()
    pipeline = MessagePipeline(relay, FakeAffiliateService(), db, conversion_enabled=True)
    runtime = TelegramRuntime(settings)
    runtime.client = FakeHistoryClient([
        make_message(30, 1, None, grouped_id=700),
        make_message(29, 2, "https://shopee.com.br/product/1/2", grouped_id=700),
        make_message(28, 3, "https://amazon.com.br/dp/B012345678"),
    ])
    runtime.source_entities = [SimpleNamespace(id=-100123, title="Origem")]
    runtime.pipeline = pipeline
    runtime._ready = True
    runtime._processing_lock = asyncio.Lock()
    runtime._replay_lock = asyncio.Lock()

    summary = await runtime.replay_last_links(100)

    assert summary.links_selected == 2
    assert summary.groups_republished == 2
    assert relay.forwarded == [[28], [29, 30]] or relay.forwarded == [[29, 30], [28]]
    album_event = db.event_status("-100123:album:700")
    assert album_event == "FORWARDED_WITH_CONVERSION_WARNINGS"

    second_summary = await runtime.replay_last_links(100)
    assert second_summary.groups_republished == 0
    assert second_summary.groups_already_processed == 2
    assert len(relay.forwarded) == 2


@pytest.mark.asyncio
async def test_replay_retries_explicit_failed_forward(tmp_path, monkeypatch):
    install_fake_telethon_utils(monkeypatch)
    settings = make_settings(tmp_path)
    db = Database(settings.database_path)
    relay = FakeRelay(fail_first=True)
    pipeline = MessagePipeline(relay, FakeAffiliateService(), db, conversion_enabled=True)
    runtime = TelegramRuntime(settings)
    runtime.client = FakeHistoryClient([
        make_message(50, 1, "https://shopee.com.br/product/1/2"),
    ])
    runtime.source_entities = [SimpleNamespace(id=-100123, title="Origem")]
    runtime.pipeline = pipeline
    runtime._ready = True
    runtime._processing_lock = asyncio.Lock()
    runtime._replay_lock = asyncio.Lock()

    first = await runtime.replay_last_links(100)
    assert first.groups_failed == 1
    assert db.event_status("-100123:message:50") == "FAILED_RELAY"

    second = await runtime.replay_last_links(100)
    assert second.groups_republished == 1
    assert db.event_status("-100123:message:50") == "FORWARDED_WITH_CONVERSION_WARNINGS"
    assert relay.forwarded == [[50]]


@pytest.mark.asyncio
async def test_history_scan_flushes_last_album_even_when_scan_limit_ends_on_it(tmp_path):
    settings = make_settings(tmp_path)
    runtime = TelegramRuntime(settings)
    album_messages = [
        make_message(62, 1, "https://shopee.com.br/product/1/2", grouped_id=900),
        make_message(61, 2, None, grouped_id=900),
    ]
    runtime.client = FakeHistoryClient(album_messages)

    groups, scanned = await runtime._collect_source_history(
        entity=SimpleNamespace(id=-100123),
        chat_id=-100123,
        target_links=1,
        scan_limit=2,
    )

    assert scanned == 2
    assert len(groups) == 1
    assert groups[0].event_key == "-100123:album:900"
    assert [message.id for message in groups[0].messages] == [61, 62]
    assert len(groups[0].candidates) == 1


@pytest.mark.asyncio
async def test_replay_continues_when_one_source_history_is_unavailable(tmp_path, monkeypatch):
    install_fake_telethon_utils(monkeypatch)
    settings = make_settings(tmp_path)
    db = Database(settings.database_path)
    relay = FakeRelay()
    pipeline = MessagePipeline(relay, FakeAffiliateService(), db, conversion_enabled=True)

    class MultiSourceClient:
        async def iter_messages(self, entity, limit):
            if entity.id == -100111:
                raise PermissionError("sem acesso ao histórico")
            yield make_message(70, 1, "https://shopee.com.br/product/1/2")

    runtime = TelegramRuntime(settings)
    runtime.client = MultiSourceClient()
    runtime.source_entities = [
        SimpleNamespace(id=-100111, title="Origem privada"),
        SimpleNamespace(id=-100222, title="Origem pública"),
    ]
    runtime.pipeline = pipeline
    runtime._ready = True
    runtime._processing_lock = asyncio.Lock()
    runtime._replay_lock = asyncio.Lock()

    summary = await runtime.replay_last_links(100)

    assert len(summary.source_failures) == 1
    assert "Origem privada" in summary.source_failures[0]
    assert summary.groups_republished == 1
    assert relay.forwarded == [[70]]
