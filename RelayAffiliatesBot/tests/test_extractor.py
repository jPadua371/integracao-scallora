from types import SimpleNamespace

from app.links.extractor import extract_from_messages


def test_extracts_only_direct_product_urls_from_visible_hidden_and_button_links():
    message = SimpleNamespace(
        message=(
            "Oferta https://shopee.com.br/product/10/20 e "
            "https://amazon.com.br/dp/B012345678. "
            "Encurtado https://amzn.to/xpto e página inicial https://www.amazon.com.br/"
        ),
        entities=[
            SimpleNamespace(url="https://shopee.com.br/product/10/20"),
            SimpleNamespace(url="https://s.shopee.com.br/short"),
        ],
        reply_markup=SimpleNamespace(rows=[SimpleNamespace(buttons=[
            SimpleNamespace(url="https://www.aliexpress.com/item/100500123456.html")
        ])]),
    )
    links = extract_from_messages([message])
    assert [(item.marketplace, item.source) for item in links] == [
        ("shopee", "text"), ("amazon", "text"), ("aliexpress", "button")
    ]


def test_rejects_custom_group_shorteners_and_lookalike_hosts():
    message = SimpleNamespace(
        message=(
            "https://cupom-grupo.example/abc "
            "https://shope.ee/abc "
            "https://s.click.aliexpress.com/e/_abc "
            "https://amazon.com.br.evil.example/dp/B012345678 "
            "https://amazon.com.br/ofertas"
        ),
        entities=[],
        reply_markup=None,
    )
    assert extract_from_messages([message]) == []


def test_rejects_http_and_urls_with_embedded_credentials_or_untrusted_port():
    message = SimpleNamespace(
        message=(
            "http://amazon.com.br/dp/B012345678 "
            "https://user:pass@amazon.com.br/dp/B012345678 "
            "https://amazon.com.br:9443/dp/B012345678 "
            "https://amazon.com.br:99999/dp/B012345678"
        ),
        entities=[],
        reply_markup=None,
    )
    assert extract_from_messages([message]) == []


def test_inspection_marks_entire_mixed_message_as_ineligible():
    from app.links.extractor import inspect_message_links

    message = SimpleNamespace(
        message="Produto https://shopee.com.br/product/10/20 e cupom https://encurtador.do.grupo/x",
        entities=[],
        reply_markup=None,
    )
    candidates, rejected = inspect_message_links([message])
    assert [item.marketplace for item in candidates] == ["shopee"]
    assert rejected == ["https://encurtador.do.grupo/x"]
