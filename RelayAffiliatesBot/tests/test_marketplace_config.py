from __future__ import annotations

from dataclasses import replace

import pytest

from app.affiliates.marketplace_config import MARKETPLACE_LABELS, MarketplaceConfigStore
from app.config import Settings


def make_settings(tmp_path):
    return Settings(
        telegram_api_id=123,
        telegram_api_hash="a" * 32,
        telegram_phone="+5511999999999",
        source_chats=("@source",),
        destination_chat="@destination",
        telegram_session_path=tmp_path / "session",
        database_path=tmp_path / "relay.sqlite3",
        admin_password_path=tmp_path / "admin.json",
        conversion_enabled=True,
        affiliate_sub_id="test",
        shopee_api_enabled=False,
        shopee_app_id="",
        shopee_secret="",
        shopee_sub_ids=(),
        affiliate_config_path=tmp_path / "marketplaces.json",
    )


def test_marketplace_config_has_separate_settings_for_all_known_markets(tmp_path):
    store = MarketplaceConfigStore(tmp_path / "marketplaces.json")
    config = store.load()
    assert set(config) == set(MARKETPLACE_LABELS)
    assert config["mercadolivre"]["mode"] == "manual"


def test_shopee_api_mode_requires_app_id_and_secret(tmp_path):
    store = MarketplaceConfigStore(tmp_path / "marketplaces.json")
    with pytest.raises(ValueError, match="App ID e Secret"):
        store.save_marketplace("shopee", {"mode": "api_then_manual", "app_id": "", "secret": ""})


def test_shopee_configuration_is_saved_with_maximum_five_sub_ids(tmp_path):
    store = MarketplaceConfigStore(tmp_path / "marketplaces.json")
    store.save_marketplace(
        "shopee",
        {
            "mode": "api_then_manual",
            "app_id": "app-123",
            "secret": "secret-456",
            "sub_ids": "telegram, canal_a, origem_b, campanha, post, extra",
        },
    )
    loaded = store.load()
    assert loaded["shopee"]["app_id"] == "app-123"
    assert loaded["shopee"]["sub_ids"] == ["telegram", "canal_a", "origem_b", "campanha", "post"]


def test_amazon_tag_requires_nonempty_value_and_is_persisted(tmp_path):
    store = MarketplaceConfigStore(tmp_path / "marketplaces.json")
    with pytest.raises(ValueError, match="tag"):
        store.save_marketplace("amazon", {"mode": "tag_then_manual", "tracking_tag": ""})
    store.save_marketplace("amazon", {"mode": "tag_then_manual", "tracking_tag": "minhaloja-20"})
    assert store.load()["amazon"]["tracking_tag"] == "minhaloja-20"


def test_unknown_marketplace_is_rejected(tmp_path):
    store = MarketplaceConfigStore(tmp_path / "marketplaces.json")
    with pytest.raises(ValueError, match="desconhecido"):
        store.save_marketplace("inventado", {"mode": "manual"})
