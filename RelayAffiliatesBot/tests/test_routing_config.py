import pytest

from app.routing import RoutingConfig, RoutingConfigStore, format_route_lines, parse_route_lines
from app.config import Settings


def make_settings(tmp_path):
    return Settings(
        telegram_api_id=123,
        telegram_api_hash="a" * 32,
        telegram_phone="+5511999999999",
        source_chats=("@old_source",),
        destination_chat="@old_destination",
        telegram_session_path=tmp_path / "session",
        database_path=tmp_path / "db.sqlite3",
        admin_password_path=tmp_path / "admin.json",
        conversion_enabled=True,
        affiliate_sub_id="test",
        shopee_api_enabled=False,
        shopee_app_id="",
        shopee_secret="",
        shopee_sub_ids=(),
        routing_config_path=tmp_path / "routing.json",
    )


def test_multiple_sources_can_route_to_multiple_destinations_and_persist(tmp_path):
    settings = make_settings(tmp_path)
    config = RoutingConfig(
        sources=("@source_a", "@source_b"),
        destinations=("@dest_1", "@dest_2", "-100123"),
        routes={
            "@source_a": ("@dest_1", "@dest_2"),
            "@source_b": ("-100123",),
        },
        publisher_mode="user",
    )
    store = RoutingConfigStore(settings.routing_config_path)
    store.save(config)

    loaded = store.load(settings)
    assert loaded.sources == ("@source_a", "@source_b")
    assert loaded.destinations == ("@dest_1", "@dest_2", "-100123")
    assert loaded.routes["@source_a"] == ("@dest_1", "@dest_2")
    assert loaded.routes["@source_b"] == ("-100123",)


def test_route_text_round_trip():
    raw = "@origem_a -> @destino_1, @destino_2\n@origem_b -> -100123"
    routes = parse_route_lines(raw)
    assert routes == {
        "@origem_a": ("@destino_1", "@destino_2"),
        "@origem_b": ("-100123",),
    }
    assert parse_route_lines(format_route_lines(routes)) == routes


def test_route_validation_rejects_missing_and_unknown_destinations():
    invalid = RoutingConfig(
        sources=("@source_a", "@source_b"),
        destinations=("@dest_a",),
        routes={"@source_a": ("@dest_unknown",)},
    )
    errors = invalid.validate()
    assert any("não possui destino" in item for item in errors)
    assert any("não cadastrado" in item for item in errors)


def test_bot_mode_requires_full_token_not_numeric_bot_id():
    config = RoutingConfig(
        sources=("@source",), destinations=("@destination",),
        routes={"@source": ("@destination",)},
        publisher_mode="bot", bot_token="123456789",
    )
    assert any("token completo" in item for item in config.validate())


def test_parse_route_lines_rejects_duplicate_source():
    with pytest.raises(ValueError, match="mais de uma vez"):
        parse_route_lines("@source -> @dest\n@source -> @dest")


def test_admin_can_open_panel_before_routing_is_configured(tmp_path):
    from dataclasses import replace

    settings = replace(make_settings(tmp_path), source_chats=(), destination_chat="")
    assert settings.validate(require_routes=False) == []
    errors = settings.validate()
    assert any("Configure origens" in item for item in errors)


def test_routing_rejects_duplicate_source_or_destination_entries():
    config = RoutingConfig(
        sources=("@source", "@source"),
        destinations=("@destination", "@destination"),
        routes={"@source": ("@destination",)},
    )
    errors = config.validate()
    assert any("origens duplicadas" in item for item in errors)
    assert any("destinos duplicados" in item for item in errors)
