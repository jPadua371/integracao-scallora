from __future__ import annotations

from urllib.parse import parse_qs, urlsplit

import pytest

from app.affiliates.amazon import AmazonAssociateTagAdapter
from app.core.models import LinkCandidate


@pytest.mark.asyncio
async def test_amazon_adapter_adds_associate_tag_to_product_url():
    adapter = AmazonAssociateTagAdapter("minhaloja-20")
    candidate = LinkCandidate("https://www.amazon.com.br/dp/B0ABC12345?th=1", "amazon")

    result = await adapter.convert(candidate)

    assert result.success
    assert result.status == "TAG_APPLIED"
    assert parse_qs(urlsplit(result.affiliate_url).query) == {"th": ["1"], "tag": ["minhaloja-20"]}


@pytest.mark.asyncio
async def test_amazon_adapter_replaces_existing_tag_instead_of_duplicating():
    adapter = AmazonAssociateTagAdapter("nova-tag-20")
    candidate = LinkCandidate("https://amazon.com.br/dp/B0ABC12345?tag=tag-antiga", "amazon")
    result = await adapter.convert(candidate)

    assert result.success
    assert parse_qs(urlsplit(result.affiliate_url).query)["tag"] == ["nova-tag-20"]


@pytest.mark.asyncio
async def test_amazon_adapter_leaves_short_links_for_manual_mapping():
    adapter = AmazonAssociateTagAdapter("minhaloja-20")
    candidate = LinkCandidate("https://amzn.to/abc123", "amazon")
    result = await adapter.convert(candidate)
    assert not result.success
    assert result.status == "SHORT_URL_UNRESOLVED"


@pytest.mark.asyncio
async def test_amazon_adapter_requires_a_product_asin():
    adapter = AmazonAssociateTagAdapter("minhaloja-20")
    candidate = LinkCandidate("https://www.amazon.com.br/gp/bestsellers", "amazon")
    result = await adapter.convert(candidate)
    assert not result.success
    assert result.status == "PRODUCT_ID_NOT_FOUND"
