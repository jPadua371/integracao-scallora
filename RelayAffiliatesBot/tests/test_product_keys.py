from app.links.product_keys import product_key


def test_extracts_known_product_keys():
    assert product_key("mercadolivre", "https://produto.mercadolivre.com.br/MLB-123456789-item") == "MLB123456789"
    assert product_key("shopee", "https://shopee.com.br/product/123/456") == "SHOPEE:123:456"
    assert product_key("aliexpress", "https://www.aliexpress.com/item/100500123456.html") == "ALIEXPRESS:100500123456"
    assert product_key("amazon", "https://amazon.com.br/dp/B012345678") == "ASIN:B012345678"


def test_does_not_guess_unknown_product_key():
    assert product_key("magalu", "https://www.magazineluiza.com.br/categoria") is None
