from __future__ import annotations

import asyncio
import sys
from types import ModuleType, SimpleNamespace

import pytest

from app.telegram.auth import authorize_user


class FakeErrors:
    class PhoneNumberInvalidError(Exception):
        pass

    class FloodWaitError(Exception):
        def __init__(self, seconds=30):
            self.seconds = seconds

    class PhoneCodeInvalidError(Exception):
        pass

    class PhoneCodeExpiredError(Exception):
        pass

    class SessionPasswordNeededError(Exception):
        pass

    class PasswordHashInvalidError(Exception):
        pass


def install_fake_telethon(monkeypatch):
    module = ModuleType("telethon")
    module.errors = FakeErrors
    monkeypatch.setitem(sys.modules, "telethon", module)


class FakeAuthClient:
    def __init__(self, sign_in_results=None):
        self.authorized = False
        self.code_requests = 0
        self.sign_in_results = list(sign_in_results or [])
        self.calls = []

    async def connect(self):
        self.calls.append(("connect",))

    async def is_user_authorized(self):
        return self.authorized

    async def send_code_request(self, phone):
        self.code_requests += 1
        self.calls.append(("send_code_request", phone))
        return SimpleNamespace(
            phone_code_hash=f"hash-{self.code_requests}",
            type=type("SentCodeTypeApp", (), {})(),
        )

    async def sign_in(self, **kwargs):
        self.calls.append(("sign_in", kwargs))
        if self.sign_in_results:
            result = self.sign_in_results.pop(0)
            if isinstance(result, Exception):
                raise result
        self.authorized = True


@pytest.mark.asyncio
async def test_auth_sends_code_and_uses_gui_callback_instead_of_input(monkeypatch):
    install_fake_telethon(monkeypatch)
    client = FakeAuthClient()
    prompts = []

    async def request_input(kind):
        prompts.append(kind)
        return "654321"

    notices = []
    await authorize_user(client, "+5511999999999", request_input, notices.append)

    assert client.authorized
    assert client.code_requests == 1
    assert any("aplicativo Telegram" in notice for notice in notices)
    assert prompts == ["CODE"]
    assert client.calls[0] == ("connect",)
    assert client.calls[1] == ("send_code_request", "+5511999999999")
    assert client.calls[2][1]["phone_code_hash"] == "hash-1"


@pytest.mark.asyncio
async def test_auth_requests_two_factor_password_when_telegram_requires_it(monkeypatch):
    install_fake_telethon(monkeypatch)
    client = FakeAuthClient([FakeErrors.SessionPasswordNeededError()])
    prompts = []
    values = iter(["12345", "my-2fa-password"])

    async def request_input(kind):
        prompts.append(kind)
        return next(values)

    await authorize_user(client, "+5511999999999", request_input)

    assert client.authorized
    assert prompts == ["CODE", "PASSWORD"]
    assert client.calls[-1] == ("sign_in", {"password": "my-2fa-password"})


@pytest.mark.asyncio
async def test_auth_rejects_wrong_code_and_requests_another_value(monkeypatch):
    install_fake_telethon(monkeypatch)
    client = FakeAuthClient([FakeErrors.PhoneCodeInvalidError()])
    prompts = []
    values = iter(["11111", "22222"])
    notices = []

    async def request_input(kind):
        prompts.append(kind)
        return next(values)

    await authorize_user(client, "+5511999999999", request_input, notices.append)

    assert client.authorized
    assert prompts == ["CODE", "CODE"]
    assert any("incorreto" in item for item in notices)


@pytest.mark.asyncio
async def test_auth_can_request_a_fresh_code_from_the_interface(monkeypatch):
    install_fake_telethon(monkeypatch)
    client = FakeAuthClient()
    values = iter(["__RESEND__", "44444"])

    async def request_input(_kind):
        return next(values)

    await authorize_user(client, "+5511999999999", request_input)

    assert client.code_requests == 2
    assert client.calls[-1][1]["phone_code_hash"] == "hash-2"


@pytest.mark.asyncio
async def test_existing_authorized_session_does_not_request_a_new_code(monkeypatch):
    install_fake_telethon(monkeypatch)
    client = FakeAuthClient()
    client.authorized = True

    async def fail_if_called(_kind):
        raise AssertionError("não deve pedir código em uma sessão autorizada")

    await authorize_user(client, "+5511999999999", fail_if_called)
    assert client.code_requests == 0

@pytest.mark.asyncio
async def test_runtime_auth_prompt_can_receive_input_from_a_different_thread(tmp_path):
    from app.config import Settings
    from app.telegram.runtime import TelegramRuntime

    settings = Settings(
        telegram_api_id=123,
        telegram_api_hash="a" * 32,
        telegram_phone="+5511999999999",
        source_chats=("@source",),
        destination_chat="@destination",
        telegram_session_path=tmp_path / "session",
        database_path=tmp_path / "db.sqlite3",
        admin_password_path=tmp_path / "admin.json",
        conversion_enabled=True,
        affiliate_sub_id="test",
        shopee_api_enabled=False,
        shopee_app_id="",
        shopee_secret="",
        shopee_sub_ids=(),
        affiliate_config_path=tmp_path / "marketplaces.json",
    )
    runtime = TelegramRuntime(settings, interactive_auth=True)
    runtime.loop = asyncio.get_running_loop()
    task = asyncio.create_task(runtime._request_auth_input("CODE"))
    for _ in range(100):
        if runtime._auth_pending is not None:
            break
        await asyncio.sleep(0)
    assert runtime._auth_pending is not None

    assert runtime.submit_auth_input("98765")
    assert await task == "98765"
    assert runtime._auth_pending is None
