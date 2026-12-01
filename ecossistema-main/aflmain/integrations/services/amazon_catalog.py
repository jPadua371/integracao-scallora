"""Helpers locais para identificar produtos Amazon sem busca aproximada."""
from __future__ import annotations

import re
from urllib.parse import urlsplit

ASIN_RE = re.compile(r"/(?:dp|gp/product)/([A-Z0-9]{10})(?:[/?]|$)", re.IGNORECASE)
ALLOWED_HOST = "amazon.com.br"


def extract_amazon_asin(product_url: str | None) -> str | None:
    """Extrai ASIN apenas de URL HTTP(S) da loja Amazon Brasil e caminho conhecido."""
    try:
        parsed = urlsplit(str(product_url or ""))
    except ValueError:
        return None
    host = (parsed.hostname or "").lower().rstrip(".")
    if parsed.scheme.lower() not in {"http", "https"} or not (
        host == ALLOWED_HOST or host.endswith("." + ALLOWED_HOST)
    ):
        return None
    match = ASIN_RE.search(parsed.path)
    return match.group(1).upper() if match else None
