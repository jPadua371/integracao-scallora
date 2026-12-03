from types import SimpleNamespace

import pytest

from app.telegram.relay import TelegramRelay


class FakeClient:
    def __init__(self):
        self.forward_calls = []
        self.edit_calls = []

    async def forward_messages(self, destination, messages, **kwargs):
        self.forward_calls.append((destination, messages, kwargs))
        return [SimpleNamespace(id=100)]

    async def send_message(self, entity, message, **kwargs):
        return SimpleNamespace(id=101)

    async def edit_message(self, entity, message_id, text, **kwargs):
        self.edit_calls.append((entity, message_id, text, kwargs))
        return SimpleNamespace(id=message_id)


@pytest.mark.asyncio
async def test_relay_forwards_album_as_album():
    client = FakeClient()
    relay = TelegramRelay(client, "destination")
    messages = [SimpleNamespace(id=1, grouped_id=99), SimpleNamespace(id=2, grouped_id=99)]
    result = await relay.forward(messages)
    assert result[0].id == 100
    assert client.forward_calls[0][2] == {"as_album": True}


@pytest.mark.asyncio
async def test_relay_does_not_force_album_for_single_message():
    client = FakeClient()
    relay = TelegramRelay(client, "destination")
    await relay.forward([SimpleNamespace(id=1, grouped_id=None)])
    assert client.forward_calls[0][2] == {}


@pytest.mark.asyncio
async def test_telethon_relay_edits_forwarded_message_with_template():
    client = FakeClient()
    relay = TelegramRelay(client, "destination")
    assert await relay.apply_offer(100, "🍳 Produto\nR$ 20,00", link_urls=["https://shope.ee/a"])
    assert client.edit_calls[0][1] == 100
    assert client.edit_calls[0][2].startswith("🍳 Produto")
