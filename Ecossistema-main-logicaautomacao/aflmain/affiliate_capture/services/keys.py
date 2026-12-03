from __future__ import annotations

import hashlib
import re
from urllib.parse import parse_qs, unquote, urlparse


def product_key(marketplace: str, url: str) -> str:
    decoded = unquote(url)
    parsed = urlparse(decoded)
    path = parsed.path
    query = parse_qs(parsed.query)
    if marketplace == "mercadolivre":
        match = re.search(r"\b(MLB-?\d{6,})\b", decoded, re.I)
        if match:
            return match.group(1).replace("-", "").upper()
    elif marketplace == "shopee":
        match = re.search(r"(?:^|[-/])i\.(\d+)\.(\d+)(?:[./?&#]|$)", path, re.I) or re.search(r"/product/(\d+)/(\d+)(?:/|$)", path, re.I)
        if match:
            return f"SHOPEE:{match.group(1)}:{match.group(2)}"
        shop = (query.get("shopid") or query.get("shop_id") or [None])[0]
        item = (query.get("itemid") or query.get("item_id") or [None])[0]
        if shop and item and shop.isdigit() and item.isdigit():
            return f"SHOPEE:{shop}:{item}"
    elif marketplace == "aliexpress":
        match = re.search(r"/item/(\d{8,20})(?:\.html)?", path, re.I)
        if match:
            return f"ALIEXPRESS:{match.group(1)}"
    elif marketplace == "amazon":
        match = re.search(r"/(?:dp|gp/product|gp/aw/d)/([A-Z0-9]{10})(?:[/?]|$)", path, re.I)
        if match:
            return f"ASIN:{match.group(1).upper()}"
        if (urlparse(url).hostname or "").lower() == "link.amazon":
            token = path.strip("/")
            if re.fullmatch(r"[A-Za-z0-9]{8,12}", token):
                return f"AMAZON_SHORT:{token}"
    canonical = f"{parsed.scheme.lower()}://{(parsed.hostname or '').lower().removeprefix('www.')}{path}"
    if parsed.query:
        canonical += "?" + parsed.query
    return "URL:" + hashlib.sha256(canonical.encode()).hexdigest()
