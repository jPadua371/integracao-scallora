from __future__ import annotations

import hashlib
import json

import httpx
import pytest

from app.affiliates.shopee import ShopeeApiAdapter
from app.core.models import LinkCandidate


class FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self.payload = payload or {}

    def json(self):
        return self.payload


class FakeAsyncClient:
    response = None
    error = None
    calls = []

    def __init__(self, *args, **kwargs):
        self.options = kwargs

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return False

    async def post(self, url, *, content, headers):
        self.__class__.calls.append((url, content, headers, self.options))
        if self.__class__.error is not None:
            raise self.__class__.error
        return self.__class__.response


@pytest.fixture(autouse=True)
def reset_fake_client(monkeypatch):
    FakeAsyncClient.response = None
    FakeAsyncClient.error = None
    FakeAsyncClient.calls = []
    monkeypatch.setattr(httpx, "AsyncClient", FakeAsyncClient)


@pytest.mark.asyncio
async def test_shopee_api_generates_short_link_and_signs_request():
    FakeAsyncClient.response = FakeResponse(
        payload={"data": {"generateShortLink": {"shortLink": "https://shope.ee/affiliate123"}}}
    )
    adapter = ShopeeApiAdapter("app-123", "secret-456", ("telegram", "campaign-a"))

    result = await adapter.convert(LinkCandidate("https://shopee.com.br/product/123/456", "shopee"))

    assert result.success
    assert result.affiliate_url == "https://shope.ee/affiliate123"
    assert result.status == "CONVERTED"
    url, content, headers, options = FakeAsyncClient.calls[0]
    assert url == adapter.endpoint
    body = json.loads(content)
    assert "generateShortLink" in body["query"]
    assert 'originUrl: "https://shopee.com.br/product/123/456"' in body["query"]
    assert 'subIds: ["telegram", "campaign-a"]' in body["query"]
    auth = headers["Authorization"]
    prefix = "SHA256 Credential=app-123, Timestamp="
    assert auth.startswith(prefix)
    timestamp, signature = auth.removeprefix(prefix).split(", Signature=")
    expected = hashlib.sha256(("app-123" + timestamp + content.decode("utf-8") + "secret-456").encode()).hexdigest()
    assert signature == expected
    assert options["timeout"].connect == 20.0


@pytest.mark.asyncio
async def test_shopee_api_rejection_returns_failure_without_fake_link():
    FakeAsyncClient.response = FakeResponse(
        payload={"errors": [{"message": "permission denied"}]}
    )
    adapter = ShopeeApiAdapter("app-123", "secret-456")

    result = await adapter.convert(LinkCandidate("https://shopee.com.br/product/123/456", "shopee"))

    assert not result.success
    assert result.affiliate_url is None
    assert result.status == "API_ERROR"
    assert "permission denied" in result.reason


@pytest.mark.asyncio
async def test_shopee_network_timeout_is_a_conversion_failure_not_exception():
    FakeAsyncClient.error = httpx.ReadTimeout("timed out")
    adapter = ShopeeApiAdapter("app-123", "secret-456")

    result = await adapter.convert(LinkCandidate("https://shopee.com.br/product/123/456", "shopee"))

    assert not result.success
    assert result.status == "NETWORK_ERROR"
    assert result.affiliate_url is None
