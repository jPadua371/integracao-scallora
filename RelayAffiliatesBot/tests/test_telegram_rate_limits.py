import asyncio

import httpx
import pytest

from app.telegram.relay import BotApiClient, _with_flood_wait


@pytest.mark.asyncio
async def test_bot_api_waits_retry_after_before_retrying(monkeypatch):
    responses = [
        httpx.Response(429, json={"ok": False, "error_code": 429, "description": "Too Many Requests",
                                  "parameters": {"retry_after": 3}}),
        httpx.Response(200, json={"ok": True, "result": {"id": 9}}),
    ]
    waits = []

    async def sleep(seconds):
        waits.append(seconds)

    monkeypatch.setattr(asyncio, "sleep", sleep)

    async def handler(_request):
        return responses.pop(0)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    bot = BotApiClient("123456:" + "x" * 32, http=client)
    assert await bot.call("sendMessage", {"chat_id": "@dest", "text": "test"}) == {"id": 9}
    assert waits == [3]
    await client.aclose()


@pytest.mark.asyncio
async def test_telethon_flood_wait_is_respected_before_retry(monkeypatch):
    waits = []
    calls = 0

    async def sleep(seconds):
        waits.append(seconds)

    monkeypatch.setattr(asyncio, "sleep", sleep)

    class FloodWaitError(RuntimeError):
        def __init__(self, seconds):
            super().__init__("flood")
            self.seconds = seconds

    async def operation():
        nonlocal calls
        calls += 1
        if calls == 1:
            raise FloodWaitError(4)
        return "sent"

    assert await _with_flood_wait(operation) == "sent"
    assert calls == 2
    assert waits == [4]
