from __future__ import annotations

from app.affiliates.marketplace_config import MarketplaceConfigStore
from app.affiliates.service import AffiliateService
from app.config import Settings
from app.core.models import LinkCandidate
from app.storage.database import Database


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


async def test_service_uses_amazon_tag_from_marketplace_tab_config(tmp_path):
    settings = make_settings(tmp_path)
    store = MarketplaceConfigStore(settings.affiliate_config_path, settings)
    store.save_marketplace("amazon", {"mode": "tag_then_manual", "tracking_tag": "blackrise-20"})

    service = AffiliateService(settings, Database(settings.database_path))
    result = await service.convert(LinkCandidate("https://amazon.com.br/dp/B0ABC12345", "amazon"))

    assert result.success
    assert "tag=blackrise-20" in result.affiliate_url
    assert result.status == "TAG_APPLIED"


async def test_service_stops_conversion_for_marketplace_marked_disabled(tmp_path):
    settings = make_settings(tmp_path)
    store = MarketplaceConfigStore(settings.affiliate_config_path, settings)
    store.save_marketplace("amazon", {"mode": "disabled"})
    service = AffiliateService(settings, Database(settings.database_path))

    result = await service.convert(LinkCandidate("https://amazon.com.br/dp/B0ABC12345", "amazon"))

    assert not result.success
    assert result.status == "CONVERSION_DISABLED"
