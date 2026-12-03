from __future__ import annotations

from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from app.core.models import ConversionResult, LinkCandidate
from app.links.catalog import identify_marketplace, normalized_host
from app.links.product_keys import product_key


class AmazonAssociateTagAdapter:
    """Aplica a tag de rastreamento oficial em URL direta de produto Amazon.

    Não tenta reescrever amzn.to, URLs sem ASIN ou páginas que não sejam de produto.
    Para esses casos o serviço tenta a referência manual exata.
    """

    marketplace = "amazon"

    def __init__(self, tracking_tag: str) -> None:
        self.tracking_tag = tracking_tag.strip()

    async def convert(self, candidate: LinkCandidate) -> ConversionResult:
        if not self.tracking_tag:
            return ConversionResult(candidate.url, self.marketplace, False, status="NOT_CONFIGURED",
                                    reason="ID de rastreamento dos Associados Amazon não configurada.")
        if identify_marketplace(candidate.url) != "amazon":
            return ConversionResult(candidate.url, self.marketplace, False, status="WRONG_MARKETPLACE",
                                    reason="A URL não pertence à Amazon.")
        parts = urlsplit(candidate.url)
        host = normalized_host(candidate.url)
        if host == "amzn.to":
            return ConversionResult(candidate.url, self.marketplace, False, status="SHORT_URL_UNRESOLVED",
                                    reason="Link amzn.to curto não foi expandido; cadastre a URL afiliada pronta como referência manual.")
        if not product_key("amazon", candidate.url):
            return ConversionResult(candidate.url, self.marketplace, False, status="PRODUCT_ID_NOT_FOUND",
                                    reason="A URL Amazon não contém um ASIN de produto reconhecível.")
        if not (host == "amazon.com.br" or host.endswith(".amazon.com.br") or host == "amazon.com"):
            return ConversionResult(candidate.url, self.marketplace, False, status="REGION_NOT_SUPPORTED",
                                    reason="A aplicação automática da tag está limitada a URLs Amazon Brasil e Amazon.com.")

        query = [(key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True) if key.lower() != "tag"]
        query.append(("tag", self.tracking_tag))
        affiliate_url = urlunsplit((parts.scheme or "https", parts.netloc, parts.path, urlencode(query), parts.fragment))
        return ConversionResult(
            candidate.url,
            self.marketplace,
            True,
            affiliate_url,
            status="TAG_APPLIED",
            reason=(
                "Tag de Associado aplicada à URL direta do produto. Confirme a atribuição no Verificador de Links "
                "ou nos relatórios da sua conta Amazon."
            ),
        )
