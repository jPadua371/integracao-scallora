from __future__ import annotations

from app.core.models import ConversionResult, LinkCandidate
from app.links.catalog import identify_marketplace
from app.links.product_keys import reference_key
from app.storage.database import Database


class ManualReferenceAdapter:
    """Conversão segura por associação exata previamente cadastrada pelo operador."""

    def __init__(self, marketplace: str, database: Database) -> None:
        self.marketplace = marketplace
        self.database = database

    async def convert(self, candidate: LinkCandidate) -> ConversionResult:
        key = reference_key(candidate.marketplace, candidate.url)
        reference = self.database.get_reference(candidate.marketplace, key)
        if not reference:
            return ConversionResult(candidate.url, candidate.marketplace, False,
                                    status="REFERENCE_NOT_FOUND",
                                    reason=f"Não existe link afiliado cadastrado para o produto {key}.")
        affiliate_url = reference["affiliate_url"]
        if identify_marketplace(affiliate_url) != candidate.marketplace:
            return ConversionResult(candidate.url, candidate.marketplace, False,
                                    status="INVALID_REFERENCE",
                                    reason="A referência cadastrada não pertence ao domínio reconhecido do mesmo marketplace.")
        return ConversionResult(candidate.url, candidate.marketplace, True, affiliate_url,
                                status="REFERENCE_MATCH",
                                reason=f"Referência manual exata ({key}); titularidade e atribuição devem ser confirmadas no painel do afiliado.")
