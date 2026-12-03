from app.links.catalog import identify_marketplace


def test_detects_main_marketplaces():
    cases = {
        "https://shopee.com.br/product/1/2": "shopee",
        "https://shope.ee/abc123": "shopee",
        "https://www.aliexpress.com/item/100500123456.html": "aliexpress",
        "https://meli.la/abc": "mercadolivre",
        "https://produto.mercadolivre.com.br/MLB-123456789-item": "mercadolivre",
        "https://amzn.to/abc": "amazon",
        "https://www.amazon.com.br/dp/B012345678": "amazon",
        "https://www.magazineluiza.com.br/produto/p/123": "magalu",
        "https://br.shein.com/item-p-123.html": "shein",
        "https://www.temu.com/br/item.html": "temu",
        "https://www.casasbahia.com.br/produto": "casas_bahia",
    }
    for url, expected in cases.items():
        assert identify_marketplace(url) == expected


def test_unknown_domain_is_not_marketplace():
    assert identify_marketplace("https://example.com/shopee.com.br/product") is None
