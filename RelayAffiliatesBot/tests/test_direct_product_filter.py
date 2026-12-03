import pytest

from app.links.catalog import (
    identify_direct_product_marketplace,
    is_direct_product_url,
    rejected_url_reason,
)


@pytest.mark.parametrize("url,market", [
    ("https://shopee.com.br/product/123/456", "shopee"),
    ("https://www.aliexpress.com/item/100500123456.html", "aliexpress"),
    ("https://www.mercadolivre.com.br/tenis/p/MLB12345678", "mercadolivre"),
    ("https://produto.mercadolivre.com.br/MLB-1234567890-tenis", "mercadolivre"),
    ("https://amazon.com.br/dp/B012345678", "amazon"),
    ("https://www.magazineluiza.com.br/smart-tv/p/123456", "magalu"),
    ("https://br.shein.com/camiseta-p-123456.html", "shein"),
    ("https://www.temu.com/goods.html?goods_id=123456", "temu"),
    ("https://www.casasbahia.com.br/produto/p/123456", "casas_bahia"),
    ("https://www.pontofrio.com.br/produto/p/123456", "ponto"),
    ("https://www.extra.com.br/produto/p/123456", "extra"),
    ("https://www.carrefour.com.br/produto/p/123456", "carrefour"),
    ("https://www.kabum.com.br/produto/123456/placa-de-video", "kabum"),
    ("https://www.americanas.com.br/produto/123456", "americanas"),
    ("https://www.netshoes.com.br/p/tenis-12345", "netshoes"),
    ("https://www.fastshop.com.br/produto/p/123456", "fastshop"),
])
def test_accepts_direct_product_urls(url, market):
    assert identify_direct_product_marketplace(url) == market
    assert is_direct_product_url(url)


@pytest.mark.parametrize("url", [
    "https://amzn.to/abc123",
    "https://s.shopee.com.br/abc123",
    "https://shope.ee/abc123",
    "https://meli.la/abc123",
    "https://s.click.aliexpress.com/e/_abc",
    "https://magazineluiza.onelink.me/abc",
    "https://example.com/shopee.com.br/product/123/456",
    "https://amazon.com.br/",
    "https://shopee.com.br/search?keyword=fone",
    "https://temu.com/br",
])
def test_rejects_shorteners_and_non_product_pages(url):
    assert identify_direct_product_marketplace(url) is None
    assert not is_direct_product_url(url)


def test_rejection_reason_explains_shortener_policy():
    assert "Encurtador" in rejected_url_reason("https://amzn.to/abc")


def test_rejects_product_path_wrapping_external_redirect_in_query():
    url = "https://www.amazon.com.br/dp/B012345678?url=https%3A%2F%2Fexample.com%2Foffer"
    assert identify_direct_product_marketplace(url) is None
    assert not is_direct_product_url(url)


def test_accepts_normal_marketplace_tracking_query_parameters():
    url = "https://www.amazon.com.br/dp/B012345678?tag=meutag-20&ref=abc"
    assert identify_direct_product_marketplace(url) == "amazon"
