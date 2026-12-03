import pytest

from app.affiliates.manual import ManualReferenceAdapter
from app.core.models import LinkCandidate
from app.links.product_keys import reference_key
from app.storage.database import Database


@pytest.mark.asyncio
async def test_manual_reference_uses_exact_url_for_marketplace_without_product_key(tmp_path):
    db = Database(tmp_path / "manual.sqlite3")
    original = "https://www.magazineluiza.com.br/produto-exemplo/p/sku-abc"
    affiliate = "https://www.magazineluiza.com.br/link-afiliado"
    db.add_reference("magalu", reference_key("magalu", original), original, affiliate)

    result = await ManualReferenceAdapter("magalu", db).convert(
        LinkCandidate(original, "magalu")
    )
    assert result.success is True
    assert result.affiliate_url == affiliate
    assert result.status == "REFERENCE_MATCH"


@pytest.mark.asyncio
async def test_manual_reference_does_not_match_different_url(tmp_path):
    db = Database(tmp_path / "manual.sqlite3")
    original = "https://www.magazineluiza.com.br/produto-exemplo/p/sku-abc"
    db.add_reference("magalu", reference_key("magalu", original), original,
                     "https://www.magazineluiza.com.br/link-afiliado")

    result = await ManualReferenceAdapter("magalu", db).convert(
        LinkCandidate("https://www.magazineluiza.com.br/outro-produto/p/sku-def", "magalu")
    )
    assert result.success is False
    assert result.status == "REFERENCE_NOT_FOUND"
