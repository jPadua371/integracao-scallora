from types import SimpleNamespace

import pytest

from app.telegram.relay import BotApiRelay, RoutedTelegramRelay


class FakeBot:
    def __init__(self, fail_copy=False):
        self.calls = []
        self.fail_copy = fail_copy

    async def call(self, method, data=None, files=None):
        self.calls.append((method, data or {}, files))
        if method == "copyMessages":
            if self.fail_copy:
                raise RuntimeError("bot sem acesso à origem")
            return [{"message_id": 800 + index} for index, _ in enumerate(data["message_ids"])]
        if method == "sendMediaGroup":
            return [{"message_id": 900}, {"message_id": 901}]
        if method in {"sendMessage", "sendPhoto", "sendVideo", "sendAudio", "sendDocument"}:
            return {"message_id": 999}
        if method in {"editMessageText", "editMessageCaption"}:
            return {"message_id": data["message_id"]}
        raise AssertionError(method)


class FakeSource:
    async def download_media(self, message, file=bytes):
        return b"fake-media-bytes"


@pytest.mark.asyncio
async def test_bot_api_uses_copy_messages_when_bot_can_access_source():
    bot = FakeBot()
    relay = BotApiRelay(bot, "@destination", FakeSource())
    result = await relay.forward(
        [SimpleNamespace(id=11), SimpleNamespace(id=12)], source_chat="-100100"
    )
    assert [item.id for item in result] == [800, 801]
    assert bot.calls[0][0] == "copyMessages"
    assert bot.calls[0][1]["from_chat_id"] == -100100


@pytest.mark.asyncio
async def test_bot_api_falls_back_to_reupload_text_when_bot_cannot_read_source():
    bot = FakeBot(fail_copy=True)
    relay = BotApiRelay(bot, "@destination", FakeSource())
    result = await relay.forward(
        [SimpleNamespace(id=13, message="Oferta https://shopee.com.br/x", text_html="Oferta https://shopee.com.br/x", media=None)],
        source_chat="-100100",
    )
    assert result[0].id == 999
    assert bot.calls[-1][0] == "sendMessage"
    assert bot.calls[-1][1]["chat_id"] == "@destination"


@pytest.mark.asyncio
async def test_bot_api_reuploads_media_if_copy_is_not_allowed():
    bot = FakeBot(fail_copy=True)
    message = SimpleNamespace(
        id=14,
        message="Legenda",
        text_html="Legenda",
        media=object(),
        photo=object(),
        file=SimpleNamespace(mime_type="image/jpeg", name="foto.jpg"),
        noforwards=False,
    )
    relay = BotApiRelay(bot, "@destination", FakeSource())
    result = await relay.forward([message], source_chat="-100100")
    assert result[0].id == 999
    assert bot.calls[-1][0] == "sendPhoto"
    assert bot.calls[-1][2]["photo"][1] == b"fake-media-bytes"


@pytest.mark.asyncio
async def test_bot_api_does_not_bypass_protected_content():
    bot = FakeBot(fail_copy=True)
    message = SimpleNamespace(id=15, message="texto", text_html="texto", media=object(), noforwards=True)
    relay = BotApiRelay(bot, "@destination", FakeSource())
    with pytest.raises(RuntimeError, match="protegida contra cópia"):
        await relay.forward([message], source_chat="-100100")


class FakeDestinationRelay:
    def __init__(self, fail=False):
        self.fail = fail
        self.forwarded = 0
        self.notices = []

    async def forward(self, messages, source_chat=None):
        if self.fail:
            raise RuntimeError("sem permissão")
        self.forwarded += 1
        return [SimpleNamespace(id=500 + self.forwarded)]

    async def send_notice(self, text, reply_to=None):
        self.notices.append((text, reply_to))
        return True


@pytest.mark.asyncio
async def test_routed_relay_fans_out_and_replies_on_each_successful_destination():
    first = FakeDestinationRelay()
    second = FakeDestinationRelay()
    relay = RoutedTelegramRelay({"@dest_a": first, "@dest_b": second})
    sent = await relay.forward([SimpleNamespace(id=1)], source_chat="-1001")
    assert len(sent) == 2
    assert await relay.send_notice("relatório") is True
    assert first.notices[0][1] == 501
    assert second.notices[0][1] == 501


@pytest.mark.asyncio
async def test_routed_relay_keeps_success_when_another_destination_fails():
    working = FakeDestinationRelay()
    failing = FakeDestinationRelay(fail=True)
    relay = RoutedTelegramRelay({"@ok": working, "@fail": failing})
    sent = await relay.forward([SimpleNamespace(id=1)], source_chat="-1001")
    assert len(sent) == 1
    assert relay.partial_failures
    assert await relay.send_notice("aviso") is True
    assert len(working.notices) == 1
    assert failing.notices == []

@pytest.mark.asyncio
async def test_partial_destination_retry_skips_already_delivered_destination(tmp_path):
    from app.storage.database import Database

    db = Database(tmp_path / "routes.sqlite3")
    assert db.claim_event("event:1", "source", [1]) is True
    first_ok = FakeDestinationRelay()
    first_fail = FakeDestinationRelay(fail=True)
    first = RoutedTelegramRelay({"@dest_ok": first_ok, "@dest_retry": first_fail}, database=db)
    first.set_event_key("event:1")
    await first.forward([SimpleNamespace(id=1)], source_chat="source")
    assert db.list_delivered_destinations("event:1") == {"@dest_ok": [501]}
    assert first.partial_failures

    db.update_event("event:1", "PARTIAL_DESTINATION_FAILURE", error="@dest_retry indisponível")
    assert db.claim_event("event:1", "source", [1]) is True
    second_ok = FakeDestinationRelay()
    second_retry = FakeDestinationRelay()
    second = RoutedTelegramRelay({"@dest_ok": second_ok, "@dest_retry": second_retry}, database=db)
    second.set_event_key("event:1")
    await second.forward([SimpleNamespace(id=1)], source_chat="source")
    assert second_ok.forwarded == 0  # a entrega anterior não é duplicada
    assert second_retry.forwarded == 1
    await second.send_notice("resultado")
    assert second_ok.notices == []  # o destino antigo já recebeu seu aviso
    assert len(second_retry.notices) == 1
    assert db.list_delivered_destinations("event:1") == {
        "@dest_ok": [501], "@dest_retry": [501]
    }


@pytest.mark.asyncio
async def test_bot_api_fallback_preserves_album_grouping():
    import json

    bot = FakeBot(fail_copy=True)
    relay = BotApiRelay(bot, "@destination", FakeSource())
    messages = [
        SimpleNamespace(id=22, grouped_id=44, message="foto 1", text_html="foto 1", media=object(),
                        photo=object(), file=SimpleNamespace(mime_type="image/jpeg", name="1.jpg"), noforwards=False),
        SimpleNamespace(id=21, grouped_id=44, message="foto 2", text_html="foto 2", media=object(),
                        photo=object(), file=SimpleNamespace(mime_type="image/jpeg", name="2.jpg"), noforwards=False),
    ]
    result = await relay.forward(messages, source_chat="-100100")
    group_call = next(call for call in bot.calls if call[0] == "sendMediaGroup")
    descriptors = json.loads(group_call[1]["media"])
    assert len(result) == 2
    assert [item["caption"] for item in descriptors] == ["foto 2", "foto 1"]


@pytest.mark.asyncio
async def test_bot_api_does_not_truncate_long_album_caption():
    bot = FakeBot(fail_copy=True)
    relay = BotApiRelay(bot, "@destination", FakeSource())
    long_caption = "x" * 1100
    messages = [
        SimpleNamespace(id=31, grouped_id=50, message=long_caption, text_html=long_caption,
                        media=object(), photo=object(), file=SimpleNamespace(mime_type="image/jpeg", name="1.jpg"), noforwards=False),
        SimpleNamespace(id=32, grouped_id=50, message="foto", text_html="foto",
                        media=object(), photo=object(), file=SimpleNamespace(mime_type="image/jpeg", name="2.jpg"), noforwards=False),
    ]
    await relay.forward(messages, source_chat="-100100")
    media_call = next(call for call in bot.calls if call[0] == "sendMediaGroup")
    assert all("caption" not in item or len(item["caption"]) <= 1024
               for item in __import__("json").loads(media_call[1]["media"]))
    assert any(call[0] == "sendMessage" and call[1]["text"] == long_caption for call in bot.calls)

@pytest.mark.asyncio
async def test_bot_api_does_not_silently_truncate_long_message_text():
    bot = FakeBot()
    relay = BotApiRelay(bot, "@destination", FakeSource())
    long_text = "oferta " * 800
    await relay._send_text(long_text)
    assert bot.calls[-1][1]["text"] == long_text


def test_runtime_pipeline_uses_destination_relation_for_each_source(tmp_path):
    from app.telegram.runtime import TelegramRuntime
    from app.routing import RoutingConfig
    from app.config import Settings

    settings = Settings(
        telegram_api_id=123,
        telegram_api_hash="a" * 32,
        telegram_phone="+5511999999999",
        source_chats=(),
        destination_chat="",
        telegram_session_path=tmp_path / "session",
        database_path=tmp_path / "db.sqlite3",
        admin_password_path=tmp_path / "admin.json",
        conversion_enabled=False,
        affiliate_sub_id="test",
        shopee_api_enabled=False,
        shopee_app_id="",
        shopee_secret="",
        shopee_sub_ids=(),
        routing_config_path=tmp_path / "routing.json",
    )
    runtime = TelegramRuntime(settings)
    runtime.routing = RoutingConfig(
        sources=("@source_a", "@source_b"),
        destinations=("@destination_1", "@destination_2"),
        routes={
            "@source_a": ("@destination_1",),
            "@source_b": ("@destination_2",),
        },
    )
    runtime.source_destinations = {
        "-1001": ("@destination_1",),
        "-1002": ("@destination_2",),
    }
    runtime.destination_relays = {
        "@destination_1": object(),
        "@destination_2": object(),
    }
    runtime.affiliate_service = object()

    first = runtime._pipeline_for_source("-1001")
    second = runtime._pipeline_for_source("-1002")
    assert first is not None and set(first.relay.relays) == {"@destination_1"}
    assert second is not None and set(second.relay.relays) == {"@destination_2"}
    assert runtime._pipeline_for_source("-1003") is None


@pytest.mark.asyncio
async def test_routed_relay_calls_pacer_before_each_destination_and_notice():
    class RecordingPacer:
        def __init__(self):
            self.calls = 0

        async def before_post(self):
            self.calls += 1
            return 5

    first = FakeDestinationRelay()
    second = FakeDestinationRelay()
    pacer = RecordingPacer()
    relay = RoutedTelegramRelay({"@one": first, "@two": second}, pacer=pacer)
    await relay.forward([SimpleNamespace(id=99)], source_chat="-1001")
    await relay.send_notice("relatório")
    assert pacer.calls == 4  # duas publicações originais + dois avisos


@pytest.mark.asyncio
async def test_bot_api_applies_template_and_adds_product_button():
    bot = FakeBot()
    relay = BotApiRelay(bot, "@destination", FakeSource())
    assert await relay.apply_offer(
        900, "🍳 Air fryer\nR$ 199,90",
        link_urls=["https://shope.ee/affiliate"], has_media=False,
    )
    method, data, _files = bot.calls[-1]
    assert method == "editMessageText"
    assert data["message_id"] == 900
    assert data["reply_markup"]["inline_keyboard"][0][0]["url"] == "https://shope.ee/affiliate"


@pytest.mark.asyncio
async def test_bot_api_uses_caption_edit_for_media_templates():
    bot = FakeBot()
    relay = BotApiRelay(bot, "@destination", FakeSource())
    assert await relay.apply_offer(
        901, "🛁 Produto\nR$ 30,00", link_urls=["https://amazon.com.br/dp/B012345678"], has_media=True,
    )
    method, data, _files = bot.calls[-1]
    assert method == "editMessageCaption"
    assert data["caption"].startswith("🛁 Produto")
    assert "disable_web_page_preview" not in data


@pytest.mark.asyncio
async def test_routed_relay_applies_offer_to_all_delivered_destinations(tmp_path):
    bot_a = FakeBot()
    bot_b = FakeBot()
    relay_a = BotApiRelay(bot_a, "@a", FakeSource())
    relay_b = BotApiRelay(bot_b, "@b", FakeSource())
    relay = RoutedTelegramRelay({"@a": relay_a, "@b": relay_b})
    await relay.forward([SimpleNamespace(id=44, message="original")], source_chat="-100123")
    assert await relay.apply_offer("Template", link_urls=["https://example.com/p"], has_media=False)
    assert bot_a.calls[-1][0] == "editMessageText"
    assert bot_b.calls[-1][0] == "editMessageText"
