from types import SimpleNamespace

import pytest

from app.messaging.templates import OfferTemplateService, TemplateStore, extract_offer_data, validate_template_body
from app.storage.database import Database
from app.categories import NATIVE_CATEGORIES


def test_native_templates_have_at_least_five_for_every_native_category(tmp_path):
    store = TemplateStore(tmp_path / "native.json")
    for category, _label in NATIVE_CATEGORIES:
        assert len(store.templates_for(category)) >= 5
        assert store.is_enabled(category) is True


def test_native_templates_do_not_repeat_previous_selection(tmp_path):
    store = TemplateStore(tmp_path / "templates.json")
    db = Database(tmp_path / "db.sqlite3")
    service = OfferTemplateService(store, db)
    message = SimpleNamespace(message="Air fryer 5 litros\nPor R$ 299,90\nCupom de 10% OFF", text="")
    from app.core.models import LinkCandidate
    candidates = [LinkCandidate("https://shopee.com.br/product/1/2", "shopee")]
    first = service.render("cozinha", [message], candidates, [])
    first_id = db.get_last_template_id("cozinha")
    second = service.render("cozinha", [message], candidates, [])
    second_id = db.get_last_template_id("cozinha")
    assert first_id and second_id and first_id != second_id
    assert "Air fryer 5 litros" in first and "R$ 299,90" in first


def test_custom_category_without_enabled_template_uses_product_and_price_only(tmp_path):
    store = TemplateStore(tmp_path / "templates.json")
    category = store.add_category("Pets")
    db = Database(tmp_path / "db.sqlite3")
    service = OfferTemplateService(store, db)
    message = SimpleNamespace(message="Cama pet tamanho M\nR$ 89,90", text="")
    from app.core.models import LinkCandidate
    candidate = LinkCandidate("https://amazon.com.br/dp/B012345678", "amazon")
    rendered = service.render(category, [message], [candidate], [])
    assert rendered == "Cama pet tamanho M\n💰 Preço: R$ 89,90"
    assert db.get_last_template_id(category) is None


def test_custom_category_can_create_and_enable_own_template(tmp_path):
    store = TemplateStore(tmp_path / "templates.json")
    category = store.add_category("Pets")
    template = store.add_template(category, "Oferta pet", "🐾 {product}\n{price_line}\n{link}")
    store.add_template(category, "Achado pet", "🐶 {product}\n{price_line}\n{link}")
    store.set_enabled(category, True)
    db = Database(tmp_path / "db.sqlite3")
    service = OfferTemplateService(store, db, chooser=lambda items: items[0])
    from app.core.models import LinkCandidate
    message = SimpleNamespace(message="Cama pet\nR$ 89,90", text="")
    candidate = LinkCandidate("https://amazon.com.br/dp/B012345678", "amazon")
    rendered = service.render(category, [message], [candidate], [])
    assert rendered.startswith("🐾 Cama pet")
    assert db.get_last_template_id(category) == template.template_id


def test_template_variables_are_validated():
    validate_template_body("{product} {link} {price_line} {promotion_line}")
    with pytest.raises(ValueError, match="Variáveis não permitidas"):
        validate_template_body("{product} {api_key}")
    with pytest.raises(ValueError, match="precisa conter {product}"):
        validate_template_body("Oferta {price}")


def test_offer_data_extracts_title_price_promotion_and_converted_link():
    from app.core.models import ConversionResult, LinkCandidate

    message = SimpleNamespace(message="Liquidificador 1200W\nDe R$ 299,90 por R$ 199,90\nCupom de 20% OFF", text="")
    candidate = LinkCandidate("https://shopee.com.br/product/1/2", "shopee")
    result = ConversionResult(candidate.url, "shopee", True, "https://shope.ee/abc", "CONVERTED", "ok")
    data = extract_offer_data([message], [candidate], [result])
    assert data["product"] == "Liquidificador 1200W"
    assert data["price"] == "R$ 199,90"
    assert "Cupom" in data["promotion"]
    assert data["link"] == "https://shope.ee/abc"


def test_custom_category_cannot_enable_rotation_with_only_one_template(tmp_path):
    store = TemplateStore(tmp_path / "templates.json")
    category = store.add_category("Pets")
    store.add_template(category, "Oferta pet", "🐾 {product}\n{price_line}")
    with pytest.raises(ValueError, match="pelo menos dois"):
        store.set_enabled(category, True)
    assert store.is_enabled(category) is False


def test_optional_price_and_promotion_lines_are_removed_when_missing(tmp_path):
    store = TemplateStore(tmp_path / "templates.json")
    db = Database(tmp_path / "db.sqlite3")
    service = OfferTemplateService(store, db, chooser=lambda items: items[0])
    message = SimpleNamespace(message="Fone Bluetooth sem fio", text="")
    from app.core.models import LinkCandidate
    candidate = LinkCandidate("https://shopee.com.br/product/1/2", "shopee")
    rendered = service.render("cozinha", [message], [candidate], [])
    assert "Fone Bluetooth sem fio" in rendered
    assert "R$" not in rendered
    assert "Promoção" not in rendered
    assert "💰 " not in rendered


def test_custom_category_slug_normalizes_portuguese_accents(tmp_path):
    store = TemplateStore(tmp_path / "templates.json")
    assert store.add_category("Cães e Acessórios") == "caes_e_acessorios"
