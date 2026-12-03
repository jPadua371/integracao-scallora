from app.config import Settings
from app.routing import RoutingConfig, RoutingConfigStore


def _settings(tmp_path):
    return Settings(
        telegram_api_id=123, telegram_api_hash="a" * 32, telegram_phone="+5511999999999",
        source_chats=(), destination_chat="", telegram_session_path=tmp_path / "session",
        database_path=tmp_path / "db.sqlite3", admin_password_path=tmp_path / "admin.json",
        conversion_enabled=True, affiliate_sub_id="test", shopee_api_enabled=False,
        shopee_app_id="", shopee_secret="", shopee_sub_ids=(),
        routing_config_path=tmp_path / "routing.json",
    )


def test_category_routes_only_to_destinations_marked_for_source_category(tmp_path):
    config = RoutingConfig(
        sources=(), destinations=("-100kitchen", "-100general"), routes={},
        category_mode=True,
        source_categories={"cozinha": ("@kitchen_source",), "quarto": ("@bedroom_source",)},
        enabled_categories=("cozinha", "quarto"),
        destination_names={"-100kitchen": "Ofertas cozinha", "-100general": "Ofertas gerais"},
        destination_categories={"-100kitchen": ("cozinha",), "-100general": ("cozinha", "quarto")},
    )
    assert config.routes["@kitchen_source"] == ("-100kitchen", "-100general")
    assert config.routes["@bedroom_source"] == ("-100general",)
    assert config.category_for_source("@bedroom_source") == "quarto"
    assert config.validate() == []


def test_category_routing_persists_and_round_trips(tmp_path):
    settings = _settings(tmp_path)
    store = RoutingConfigStore(settings.routing_config_path)
    config = RoutingConfig(
        sources=(), destinations=("-100kitchen",), routes={}, publisher_mode="user",
        category_mode=True, source_categories={"cozinha": ("@kitchen_source",)},
        enabled_categories=("cozinha",), destination_names={"-100kitchen": "Canal Cozinha"},
        destination_categories={"-100kitchen": ("cozinha",)},
    )
    store.save(config)
    loaded = store.load(settings)
    assert loaded.category_mode is True
    assert loaded.sources == ("@kitchen_source",)
    assert loaded.routes == {"@kitchen_source": ("-100kitchen",)}
    assert loaded.destination_names["-100kitchen"] == "Canal Cozinha"


def test_category_mode_requires_destination_category_assignment():
    config = RoutingConfig(
        sources=(), destinations=("-100kitchen",), routes={}, category_mode=True,
        source_categories={"cozinha": ("@kitchen_source",)}, enabled_categories=("cozinha",),
        destination_categories={"-100kitchen": ("quarto",)},
    )
    errors = config.validate()
    assert any("categorias inexistentes" in error for error in errors)
    assert any("não possui destino associado" in error for error in errors)
