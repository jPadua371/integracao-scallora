from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import parse_qs, urlparse

URL_RE = re.compile(r"(?i)\bhttps?://[^\s<>\"']+")
TRAILING = ".,;:!?)]}»”'\""

# Hosts de lojas aceitos. Encurtadores somente quando pertencem ao próprio marketplace.
DIRECT_HOSTS = {
    "shopee": {"shopee.com.br", "shopee.com"},
    "aliexpress": {"aliexpress.com", "pt.aliexpress.com"},
    "mercadolivre": {"mercadolivre.com.br", "produto.mercadolivre.com.br"},
    "amazon": {"amazon.com.br", "amazon.com"},
    "magalu": {"magazineluiza.com.br", "magazinevoce.com.br"},
    "shein": {"br.shein.com", "shein.com"},
    "temu": {"temu.com"},
    "casas_bahia": {"casasbahia.com.br"},
    "ponto": {"pontofrio.com.br", "ponto.com.br"},
    "extra": {"extra.com.br"},
    "carrefour": {"carrefour.com.br"},
    "kabum": {"kabum.com.br"},
    "americanas": {"americanas.com.br"},
    "netshoes": {"netshoes.com.br"},
    "fastshop": {"fastshop.com.br"},
}

# Exceções deliberadas: links curtos oficiais e exclusivos de marketplace.
# Link.amazon é o formato de compartilhamento curto da Amazon visto no log do usuário.
TRUSTED_SHORT_HOSTS = {
    "amazon": {"link.amazon", "amzn.to", "a.co"},
    "shopee": {"s.shopee.com.br", "shope.ee"},
    "mercadolivre": {"meli.la"},
    "aliexpress": {"s.click.aliexpress.com", "a.aliexpress.com"},
    "magalu": {"magazineluiza.onelink.me"},
}

REDIRECT_KEYS = {
    "url", "redirect", "redirect_url", "redirect_uri", "target", "target_url",
    "destination", "destination_url", "dest", "goto", "go", "to", "u",
}

PATH_PATTERNS = {
    "shopee": (r"/product/\d+/\d+/?$", r"-i\.\d+\.\d+(?:/|$)"),
    "aliexpress": (r"/item/\d{8,20}(?:\.html)?/?$",),
    "mercadolivre": (r"(?:^|/)MLB-?\d{6,}(?:-[^/]+)?(?:/|$)", r"(?:^|/)p/MLB-?\d{6,}(?:-[^/]+)?(?:/|$)"),
    "amazon": (r"/(?:dp|gp/product|gp/aw/d)/[a-z0-9]{10}/?$",),
    "magalu": (r"(?:^|/)p/[^/]+/?$", r"(?:^|/)produto/[^/]+/?$"),
    "shein": (r"-p-\d+\.html$", r"/product-p-\d+\.html$"),
    "temu": (r"/goods\.html$", r"-g-\d+\.html$"),
    "casas_bahia": (r"(?:^|/)(?:p|produto)/[^/]+/?$",),
    "ponto": (r"(?:^|/)(?:p|produto)/[^/]+/?$",),
    "extra": (r"(?:^|/)(?:p|produto)/[^/]+/?$",),
    "carrefour": (r"(?:^|/)(?:p|produto)/[^/]+/?$", r"/-/a-\d+/?$"),
    "kabum": (r"(?:^|/)produto/\d+(?:/[^/]+)?/?$",),
    "americanas": (r"(?:^|/)produto/\d+(?:/[^/]+)?/?$", r"(?:^|/)p/[^/]+/?$"),
    "netshoes": (r"(?:^|/)(?:p|produto)/[^/]+/?$", r"/[^/]+-\d+/p/?$"),
    "fastshop": (r"(?:^|/)(?:p|produto)/[^/]+/?$",),
}


@dataclass(frozen=True)
class LinkCandidate:
    url: str
    marketplace: str
    source: str = "text"


def normalize_host(url: str) -> str:
    try:
        parsed = urlparse(url.strip())
        host = (parsed.hostname or "").encode("idna").decode("ascii").lower().rstrip(".")
        return host.removeprefix("www.")
    except (ValueError, UnicodeError):
        return ""


def identify_marketplace(url: str) -> str | None:
    host = normalize_host(url)
    for marketplace, hosts in DIRECT_HOSTS.items():
        if host in hosts:
            return marketplace
    for marketplace, hosts in TRUSTED_SHORT_HOSTS.items():
        if host in hosts:
            return marketplace
    return None


def _has_redirect_query(query: dict[str, list[str]]) -> bool:
    return any(key.lower() in REDIRECT_KEYS and any(str(v).strip() for v in values) for key, values in query.items())


def identify_product_link(url: str) -> str | None:
    try:
        parsed = urlparse(url.strip())
        port = parsed.port
    except (ValueError, AttributeError):
        return None
    if parsed.scheme.lower() != "https" or not parsed.hostname or parsed.username or parsed.password or port not in (None, 443):
        return None
    host = normalize_host(url)
    if _has_redirect_query(parse_qs(parsed.query)):
        return None
    for marketplace, hosts in TRUSTED_SHORT_HOSTS.items():
        if host in hosts:
            # Apenas tokens curtos simples; nunca aceita query de destino arbitrário.
            token = parsed.path.strip("/")
            if re.fullmatch(r"[A-Za-z0-9_-]{4,40}", token):
                return marketplace
            return None
    marketplace = next((name for name, hosts in DIRECT_HOSTS.items() if host in hosts), None)
    if not marketplace:
        return None
    if marketplace == "temu" and parsed.path.lower() == "/goods.html":
        return marketplace if (parse_qs(parsed.query).get("goods_id", [""])[0].isdigit()) else None
    if any(re.search(pattern, parsed.path.lower(), re.I) for pattern in PATH_PATTERNS.get(marketplace, ())):
        return marketplace
    return None


def rejected_reason(url: str) -> str:
    try:
        parsed = urlparse(url.strip())
        port = parsed.port
    except (ValueError, AttributeError):
        return "URL malformada."
    if parsed.scheme.lower() != "https":
        return "Somente HTTPS."
    if parsed.username or parsed.password or port not in (None, 443):
        return "URL com credenciais ou porta não permitida."
    if not normalize_host(url):
        return "Domínio inválido."
    if _has_redirect_query(parse_qs(parsed.query)):
        return "Parâmetro de redirecionamento não permitido."
    market = identify_marketplace(url)
    if not market:
        return "Domínio não pertence a marketplace autorizado."
    return "Link do marketplace sem padrão reconhecido de produto."


def inspect_message_links(messages) -> tuple[list[LinkCandidate], list[str]]:
    """Aceita candidatos válidos e descarta individualmente URLs não autorizadas.

    Não rejeita uma mensagem inteira por conter um link secundário inválido: o publicador
    reconstrói o texto e inclui somente os candidatos aprovados, removendo URLs estranhas.
    """
    found: dict[str, LinkCandidate] = {}
    rejected: list[str] = []
    seen: set[str] = set()

    def inspect(raw: str, source: str):
        url = str(raw or "").strip().rstrip(TRAILING)
        if not url or url in seen:
            return
        seen.add(url)
        marketplace = identify_product_link(url)
        if marketplace:
            found.setdefault(url, LinkCandidate(url, marketplace, source))
        else:
            rejected.append(url)

    for message in messages:
        body = getattr(message, "message", None) or getattr(message, "text", None) or ""
        for url in URL_RE.findall(body):
            inspect(url, "text")
        for entity in getattr(message, "entities", None) or []:
            hidden = getattr(entity, "url", None)
            if hidden:
                inspect(hidden, "text_url")
        for row in getattr(getattr(message, "reply_markup", None), "rows", None) or []:
            for button in getattr(row, "buttons", None) or []:
                button_url = getattr(button, "url", None)
                if button_url:
                    inspect(button_url, "button")
    return list(found.values()), rejected
