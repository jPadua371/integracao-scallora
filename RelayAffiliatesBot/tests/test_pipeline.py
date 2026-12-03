from types import SimpleNamespace

import pytest

from app.core.models import ConversionResult
from app.core.pipeline import MessagePipeline
from app.storage.database import Database


class FakeRelay:
    def __init__(self):
        self.calls = []

    async def forward(self, messages, source_chat=None):
        self.calls.append("forward")
        return [SimpleNamespace(id=900)]

    async def send_notice(self, text, reply_to=None):
        self.calls.append(("notice", text, reply_to))
        return True


class FailingAffiliateService:
    def __init__(self, relay):
        self.relay = relay

    async def convert_all(self, candidates):
        assert self.relay.calls[0] == "forward"  # encaminhamento precisa vir primeiro
        raise RuntimeError("API indisponível")


class SafeAffiliateService:
    async def convert_all(self, candidates):
        return [ConversionResult(candidates[0].url, candidates[0].marketplace, False,
                                 status="API_ERROR", reason="API não respondeu")]


@pytest.mark.asyncio
async def test_original_is_forwarded_even_when_conversion_fails(tmp_path):
    db = Database(tmp_path / "pipeline.sqlite3")
    relay = FakeRelay()
    pipeline = MessagePipeline(relay, FailingAffiliateService(relay), db, conversion_enabled=True)
    message = SimpleNamespace(id=1, grouped_id=None,
                              message="https://shopee.com.br/product/1/2", entities=[], reply_markup=None)

    result = await pipeline.process("src:msg:1", "src", [message])
    assert result.forwarded is True
    assert relay.calls[0] == "forward"
    assert relay.calls == ["forward"]  # avisos de conversão não são publicados no destino
    records = db.list_conversion_attempts()
    assert len(records) == 1 and records[0]["status"] == "CONVERSION_SERVICE_ERROR"
    assert db.list_recent_events(1)[0]["status"] == "FORWARDED_WITH_CONVERSION_WARNINGS"


@pytest.mark.asyncio
async def test_failed_conversion_is_logged_locally_without_chat_notice(tmp_path):
    db = Database(tmp_path / "pipeline.sqlite3")
    relay = FakeRelay()
    pipeline = MessagePipeline(relay, SafeAffiliateService(), db, conversion_enabled=True)
    message = SimpleNamespace(id=1, grouped_id=None,
                              message="https://shopee.com.br/product/1/2", entities=[], reply_markup=None)
    result = await pipeline.process("src:msg:2", "src", [message])
    assert result.forwarded is True
    assert relay.calls[0] == "forward"
    assert relay.calls == ["forward"]
    records = db.list_conversion_attempts()
    assert len(records) == 1 and records[0]["status"] == "API_ERROR"
    assert records[0]["reason"] == "API não respondeu"
    assert db.list_recent_events(1)[0]["status"] == "FORWARDED_WITH_CONVERSION_WARNINGS"


@pytest.mark.asyncio
async def test_duplicate_event_is_not_forwarded_twice(tmp_path):
    db = Database(tmp_path / "pipeline.sqlite3")
    relay = FakeRelay()
    pipeline = MessagePipeline(relay, SafeAffiliateService(), db, conversion_enabled=True)
    message = SimpleNamespace(id=1, grouped_id=None, message="sem links", entities=[], reply_markup=None)
    first = await pipeline.process("src:msg:3", "src", [message])
    second = await pipeline.process("src:msg:3", "src", [message])
    assert first.forwarded is False
    assert "sem link HTTPS direto" in first.error
    assert second.forwarded is False
    assert relay.calls.count("forward") == 0
    assert db.list_recent_events(1)[0]["status"] == "IGNORED_BY_PRODUCT_URL_FILTER"


class SuccessfulAffiliateService:
    async def convert_all(self, candidates):
        return [ConversionResult(candidates[0].url, candidates[0].marketplace, True,
                                 affiliate_url="https://shope.ee/converted", status="CONVERTED",
                                 reason="Link afiliado retornado pela API.")]


@pytest.mark.asyncio
async def test_successful_conversion_posts_affiliate_link_after_original(tmp_path):
    db = Database(tmp_path / "pipeline.sqlite3")
    relay = FakeRelay()
    pipeline = MessagePipeline(relay, SuccessfulAffiliateService(), db, conversion_enabled=True)
    message = SimpleNamespace(id=1, grouped_id=None,
                              message="https://shopee.com.br/product/1/2", entities=[], reply_markup=None)
    result = await pipeline.process("src:msg:4", "src", [message])
    assert result.forwarded is True
    assert result.conversion_results[0].success is True
    assert relay.calls[0] == "forward"
    assert relay.calls == ["forward"]  # o link convertido será usado no template, não em aviso separado
    assert db.list_conversion_attempts()[0]["affiliate_url"] == "https://shope.ee/converted"
    assert db.list_recent_events(1)[0]["status"] == "COMPLETED_CONVERTED"


@pytest.mark.asyncio
async def test_conversion_disabled_is_logged_as_not_attempted_without_chat_notice(tmp_path):
    db = Database(tmp_path / "pipeline.sqlite3")
    relay = FakeRelay()
    pipeline = MessagePipeline(relay, SafeAffiliateService(), db, conversion_enabled=False)
    message = SimpleNamespace(id=1, grouped_id=None,
                              message="https://amazon.com.br/dp/B012345678", entities=[], reply_markup=None)
    result = await pipeline.process("src:msg:5", "src", [message])
    assert result.forwarded is True
    assert relay.calls[0] == "forward"
    assert relay.calls == ["forward"]
    assert "desativada" in db.list_conversion_attempts()[0]["reason"]


@pytest.mark.asyncio
async def test_pipeline_uses_only_selected_candidates_during_history_replay(tmp_path):
    from app.core.models import LinkCandidate

    class RecordingAffiliateService:
        def __init__(self):
            self.received = []

        async def convert_all(self, candidates):
            self.received = list(candidates)
            return [
                ConversionResult(candidate.url, candidate.marketplace, False,
                                 status="NOT_CONVERTED", reason="Sem referência")
                for candidate in candidates
            ]

    db = Database(tmp_path / "selected.sqlite3")
    relay = FakeRelay()
    affiliate = RecordingAffiliateService()
    pipeline = MessagePipeline(relay, affiliate, db, conversion_enabled=True)
    message = SimpleNamespace(
        id=88,
        grouped_id=None,
        message="https://shopee.com.br/product/1/2 https://amazon.com.br/dp/B012345678",
        entities=[],
        reply_markup=None,
    )
    selected = [LinkCandidate("https://shopee.com.br/product/1/2", "shopee")]

    result = await pipeline.process(
        "source:message:88", "source", [message], candidate_override=selected
    )

    assert result.forwarded is True
    assert len(affiliate.received) == 1
    assert affiliate.received[0].marketplace == "shopee"
    assert len(result.conversion_results) == 1


@pytest.mark.asyncio
async def test_pipeline_blocks_mixed_product_and_non_marketplace_shortener(tmp_path):
    db = Database(tmp_path / "mixed-filter.sqlite3")
    relay = FakeRelay()
    pipeline = MessagePipeline(relay, SafeAffiliateService(), db, conversion_enabled=True)
    message = SimpleNamespace(
        id=20,
        grouped_id=None,
        message="Produto https://shopee.com.br/product/10/20 e link https://cupom-meu-grupo.example/abc",
        entities=[],
        reply_markup=None,
    )

    result = await pipeline.process("src:message:20", "src", [message])

    assert result.forwarded is False
    assert not relay.calls
    event = db.list_recent_events(1)[0]
    assert event["status"] == "IGNORED_BY_PRODUCT_URL_FILTER"
    assert "cupom-meu-grupo.example" in event["error"]


@pytest.mark.asyncio
async def test_pipeline_logs_conversion_and_applies_template_without_chat_notice(tmp_path):
    class OfferRelay(FakeRelay):
        def __init__(self):
            super().__init__()
            self.offers = []

        async def apply_offer(self, text, *, link_urls=None, has_media=False):
            self.offers.append((text, link_urls, has_media))
            self.calls.append("apply_offer")
            return True

    class TemplateService:
        def render(self, category, messages, candidates, results):
            assert category == "cozinha"
            return "🍳 Novo achado!\nAir fryer\nR$ 199,90"

    class Converted:
        async def convert_all(self, candidates):
            return [ConversionResult(candidates[0].url, "shopee", True,
                                     affiliate_url="https://shope.ee/aff", status="CONVERTED", reason="ok")]

    db = Database(tmp_path / "template-pipeline.sqlite3")
    relay = OfferRelay()
    pipeline = MessagePipeline(
        relay, Converted(), db, offer_template_service=TemplateService(), category="cozinha"
    )
    message = SimpleNamespace(id=50, grouped_id=None,
                              message="Air fryer\nR$ 199,90\nhttps://shopee.com.br/product/1/2",
                              entities=[], reply_markup=None, media=None)
    result = await pipeline.process("src:message:50", "src", [message])
    assert result.forwarded is True and result.offer_applied is True
    assert relay.calls == ["forward", "apply_offer"]
    assert relay.offers[0][1] == ["https://shope.ee/aff"]
    assert relay.offers[0][2] is False
    assert len(db.list_conversion_attempts()) == 1


@pytest.mark.asyncio
async def test_pipeline_keeps_original_link_button_when_conversion_fails(tmp_path):
    class OfferRelay(FakeRelay):
        def __init__(self):
            super().__init__()
            self.offer_links = None

        async def apply_offer(self, text, *, link_urls=None, has_media=False):
            self.offer_links = link_urls
            return True

    class Failing:
        async def convert_all(self, candidates):
            return [ConversionResult(candidates[0].url, "shopee", False,
                                     status="API_ERROR", reason="offline")]

    class TemplateService:
        def render(self, category, messages, candidates, results):
            return "Produto\nR$ 10,00"

    db = Database(tmp_path / "template-failed.sqlite3")
    relay = OfferRelay()
    pipeline = MessagePipeline(relay, Failing(), db, offer_template_service=TemplateService())
    url = "https://shopee.com.br/product/1/2"
    message = SimpleNamespace(id=51, message=url, entities=[], reply_markup=None, media=None)
    await pipeline.process("src:message:51", "src", [message])
    assert relay.offer_links == [url]
