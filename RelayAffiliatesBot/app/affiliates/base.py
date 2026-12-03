from __future__ import annotations

from typing import Protocol

from app.core.models import ConversionResult, LinkCandidate


class AffiliateAdapter(Protocol):
    marketplace: str

    async def convert(self, candidate: LinkCandidate) -> ConversionResult:
        """Retorna sucesso somente quando há um link afiliado validado."""
