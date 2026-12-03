from __future__ import annotations

import re
from urllib.parse import parse_qs, unquote, urlparse


def product_key(marketplace: str, url: str) -> str | None:
    """Extrai identidade estável conhecida; não inventa SKU quando a URL não o expõe."""
    decoded = unquote(url)
    parsed = urlparse(decoded)
    path = parsed.path
    query = parse_qs(parsed.query)

    if marketplace == "mercadolivre":
        patterns = (r"\b(MLB-?\d{6,})\b", r"/p/(MLB\d{6,})", r"/(MLB\d{6,})")
        for pattern in patterns:
            match = re.search(pattern, decoded, re.I)
            if match:
                return match.group(1).replace("-", "").upper()
        for values in query.values():
            for value in values:
                match = re.search(r"\b(MLB-?\d{6,})\b", value, re.I)
                if match:
                    return match.group(1).replace("-", "").upper()

    if marketplace == "shopee":
        match = re.search(r"(?:^|[-/])i\.(\d+)\.(\d+)(?:[./?&#]|$)", path, re.I)
        if match:
            return f"SHOPEE:{match.group(1)}:{match.group(2)}"
        match = re.search(r"/product/(\d+)/(\d+)(?:/|$)", path, re.I)
        if match:
            return f"SHOPEE:{match.group(1)}:{match.group(2)}"
        shop = (query.get("shopid") or query.get("shop_id") or [None])[0]
        item = (query.get("itemid") or query.get("item_id") or [None])[0]
        if shop and item and shop.isdigit() and item.isdigit():
            return f"SHOPEE:{shop}:{item}"

    if marketplace == "aliexpress":
        match = re.search(r"/item/(\d{8,20})(?:\.html)?", path, re.I)
        if match:
            return f"ALIEXPRESS:{match.group(1)}"
        for key in ("productId", "product_id", "itemId", "item_id"):
            value = (query.get(key) or [None])[0]
            if value and re.fullmatch(r"\d{8,20}", value):
                return f"ALIEXPRESS:{value}"

    if marketplace == "amazon":
        match = re.search(r"/(?:dp|gp/product|gp/aw/d)/([A-Z0-9]{10})(?:[/?]|$)", path, re.I)
        if match:
            return f"ASIN:{match.group(1).upper()}"

    # Outros marketplaces exigem que o operador forneça uma chave inequívoca na referência.
    return None


def exact_url_reference_key(url: str) -> str:
    """Chave SHA-256 para referências exatas quando a URL não expõe SKU/ID estável."""
    import hashlib

    parsed = urlparse(url.strip())
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").lower().removeprefix("www.")
    port = parsed.port
    netloc = host if port is None or (scheme == "https" and port == 443) or (scheme == "http" and port == 80) else f"{host}:{port}"
    canonical = f"{scheme}://{netloc}{parsed.path or '/'}"
    if parsed.query:
        canonical += "?" + parsed.query
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return f"URL:{digest}"


def reference_key(marketplace: str, url: str) -> str:
    return product_key(marketplace, url) or exact_url_reference_key(url)
