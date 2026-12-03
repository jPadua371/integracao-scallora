from pathlib import Path

import pytest

from app.admin.credentials import (
    TelegramCredentialsStore,
    apply_telegram_credentials,
    validate_telegram_credentials,
)
from app.config import Settings


VALID = {"api_id": "123456", "api_hash": "a" * 32, "phone": "+5511999999999"}


def _settings(tmp_path: Path) -> Settings:
    return Settings(
        telegram_api_id=0,
        telegram_api_hash="",
        telegram_phone="",
        source_chats=(),
        destination_chat="",
        telegram_session_path=tmp_path / "session",
        database_path=tmp_path / "db.sqlite3",
        admin_password_path=tmp_path / "password.json",
        conversion_enabled=True,
        affiliate_sub_id="telegram_relay",
        shopee_api_enabled=False,
        shopee_app_id="",
        shopee_secret="",
        shopee_sub_ids=(),
        telegram_credentials_path=tmp_path / "telegram_credentials.json",
    )


def test_credentials_store_save_and_load(tmp_path):
    settings = _settings(tmp_path)
    store = TelegramCredentialsStore(settings.telegram_credentials_path)
    values = {**VALID, "conversion_enabled": "false", "affiliate_sub_id": "campanha01"}
    store.save(values)
    loaded = store.load(settings)
    assert loaded["api_id"] == "123456"
    assert loaded["api_hash"] == "a" * 32
    assert loaded["phone"] == "+5511999999999"
    assert loaded["conversion_enabled"] == "false"
    assert loaded["affiliate_sub_id"] == "campanha01"


def test_credentials_are_applied_to_settings(tmp_path):
    settings = _settings(tmp_path)
    updated = apply_telegram_credentials(settings, {**VALID, "conversion_enabled": "false", "affiliate_sub_id": "x"})
    assert updated.telegram_api_id == 123456
    assert updated.telegram_api_hash == "a" * 32
    assert updated.telegram_phone == "+5511999999999"
    assert updated.conversion_enabled is False
    assert updated.affiliate_sub_id == "x"


@pytest.mark.parametrize("values", [
    {"api_id": "0", "api_hash": "a" * 32, "phone": "+5511999999999"},
    {"api_id": "abc", "api_hash": "a" * 32, "phone": "+5511999999999"},
    {"api_id": "123", "api_hash": "short", "phone": "+5511999999999"},
    {"api_id": "123", "api_hash": "a" * 32, "phone": "11999999999"},
])
def test_invalid_credentials_are_rejected(values):
    with pytest.raises(ValueError):
        validate_telegram_credentials(values)


def test_invalid_env_api_id_does_not_block_panel_settings(tmp_path, monkeypatch):
    from app.config import Settings

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("TELEGRAM_API_ID", "not-a-number")
    monkeypatch.setenv("TELEGRAM_API_HASH", "")
    monkeypatch.setenv("TELEGRAM_PHONE", "")
    settings = Settings.from_env(env_file=tmp_path / "missing.env")
    assert settings.telegram_api_id == 0
    assert any("TELEGRAM_API_ID" in error for error in settings.validate())
