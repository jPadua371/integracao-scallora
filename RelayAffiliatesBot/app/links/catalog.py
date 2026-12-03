from __future__ import annotations

import re
from urllib.parse import parse_qs, urlparse

# Domínios conhecidos do ecossistema dos marketplaces. Esta tabela mais ampla é usada
# para validar links afiliados de saída (que podem ser encurtadores oficiais da loja).
MARKETPLACE_DOMAINS: dict[str, set[str]] = {
    "shopee": {
        "shopee.com.br", "shopee.com", "shopee.sg", "shopee.ph", "shopee.com.my",
        "shopee.co.id", "shopee.co.th", "shopee.vn", "shopee.tw", "shopee.cl",
        "shope.ee", "s.shopee.com.br",
    },
    "aliexpress": {"aliexpress.com", "aliexpress.us", "a.aliexpress.com", "s.click.aliexpress.com"},
    "mercadolivre": {
        "mercadolivre.com.br", "mercadolivre.com", "mercadolibre.com", "mercadolibre.com.ar",
        "mercadolibre.com.mx", "mercadolibre.com.co", "mercadolibre.cl", "mercadolibre.com.uy",
        "meli.la",
    },
    "amazon": {"amazon.com.br", "amazon.com", "amzn.to", "amazon.com.mx"},
    "magalu": {
        "magazineluiza.com.br", "magalu.com", "magalu.com.br", "magazineluiza.onelink.me",
        "magazinevoce.com.br",
    },
    "shein": {"shein.com", "br.shein.com", "m.shein.com"},
    "temu": {"temu.com", "www.temu.com"},
    "casas_bahia": {"casasbahia.com.br"},
    "ponto": {"pontofrio.com.br", "ponto.com.br"},
    "extra": {"extra.com.br"},
    "carrefour": {"carrefour.com.br"},
    "kabum": {"kabum.com.br"},
    "americanas": {"americanas.com.br"},
    "netshoes": {"netshoes.com.br"},
    "fastshop": {"fastshop.com.br"},
}

# Allowlist deliberadamente mais restrita para LINKS DE ENTRADA. Não inclui encurtadores
# como amzn.to, shope.ee, s.shopee.com.br, meli.la, s.click.aliexpress.com ou OneLink.
# Hosts são exatos após remover somente o prefixo www.; não aceitamos subdomínios arbitrários.
DIRECT_PRODUCT_HOSTS: dict[str, set[str]] = {
    "shopee": {"shopee.com.br"},
    "aliexpress": {"aliexpress.com", "pt.aliexpress.com"},
    "mercadolivre": {"mercadolivre.com.br", "produto.mercadolivre.com.br"},
    "amazon": {"amazon.com.br", "amazon.com"},
    "magalu": {"magazineluiza.com.br", "magazinevoce.com.br"},
    "shein": {"br.shein.com"},
    "temu": {"temu.com"},
    "casas_bahia": {"casasbahia.com.br"},
    "ponto": {"pontofrio.com.br"},
    "extra": {"extra.com.br"},
    "carrefour": {"carrefour.com.br"},
    "kabum": {"kabum.com.br"},
    "americanas": {"americanas.com.br"},
    "netshoes": {"netshoes.com.br"},
    "fastshop": {"fastshop.com.br"},
}

ASIN_RE = re.compile(r"^[A-Z0-9]{10}$", re.IGNORECASE)


def normalized_host(url: str) -> str:
    try:
        parsed = urlparse(url.strip())
        host = (parsed.hostname or "").encode("idna").decode("ascii").lower().rstrip(".")
        return host.removeprefix("www.")
    except (ValueError, UnicodeError):
        return ""


def identify_marketplace(url: str) -> str | None:
    """Reconhece domínios de marketplace inclusive links de saída oficiais encurtados."""
    host = normalized_host(url)
    if not host:
        return None
    for marketplace, domains in MARKETPLACE_DOMAINS.items():
        for domain in domains:
            if host == domain or host.endswith("." + domain):
                return marketplace
    return None


def identify_direct_product_marketplace(url: str) -> str | None:
    """Aceita somente host oficial direto + padrão conhecido de página de produto.

    Não faz requisições HTTP, não segue redirects e não expande encurtadores. Isso impede
    que um encurtador controlado por terceiro esconda o destino real.
    """
    parsed = _safe_parse(url)
    if parsed is None or parsed.scheme.lower() != "https":
        return None
    host = normalized_host(url)
    if not host or parsed.username or parsed.password or not _allowed_port(parsed):
        return None

    marketplace = next(
        (name for name, hosts in DIRECT_PRODUCT_HOSTS.items() if host in hosts),
        None,
    )
    if marketplace is None:
        return None
    path = (parsed.path or "/").lower()
    query = parse_qs(parsed.query)
    if _has_external_redirect_parameter(query):
        return None
    if _is_product_path(marketplace, path, query):
        return marketplace
    return None


def is_direct_product_url(url: str) -> bool:
    return identify_direct_product_marketplace(url) is not None


def rejected_url_reason(url: str) -> str:
    """Explica por que uma URL não pode entrar no fluxo de captura."""
    parsed = _safe_parse(url)
    if parsed is None:
        return "URL malformada."
    if parsed.scheme.lower() != "https":
        return "Somente links HTTPS diretos são aceitos."
    if parsed.username or parsed.password or not _allowed_port(parsed):
        return "URL com credenciais ou porta não permitida."
    host = normalized_host(url)
    if not host:
        return "Domínio inválido."
    if any(host == shortener or host.endswith("." + shortener) for shortener in _shortener_hosts()):
        return "Encurtador de link não é permitido; envie a URL direta do produto."
    marketplace = next(
        (name for name, hosts in DIRECT_PRODUCT_HOSTS.items() if host in hosts),
        None,
    )
    if marketplace is None:
        if identify_marketplace(url):
            return "O domínio é associado a marketplace, mas não está autorizado como URL direta de entrada."
        return "Domínio fora da lista de marketplaces permitidos."
    return "O endereço parece ser da loja, mas não corresponde a um padrão reconhecido de página de produto."


def is_http_url(url: str) -> bool:
    parsed = _safe_parse(url)
    return bool(parsed and parsed.scheme.lower() in {"http", "https"} and parsed.hostname)


def _safe_parse(url: str):
    try:
        return urlparse(url.strip())
    except (ValueError, AttributeError):
        return None


def _allowed_port(parsed) -> bool:
    try:
        return parsed.port in (None, 443)
    except ValueError:
        return False


def _shortener_hosts() -> set[str]:
    return {
        "amzn.to", "shope.ee", "s.shopee.com.br", "meli.la", "s.click.aliexpress.com",
        "magazineluiza.onelink.me",
    }



def _has_external_redirect_parameter(query: dict[str, list[str]]) -> bool:
    """Bloqueia URL de produto que carrega destino externo dentro da query string."""
    redirect_keys = {
        "url", "redirect", "redirect_url", "redirect_uri", "target", "target_url",
        "destination", "destination_url", "dest", "goto", "go", "to", "u",
    }
    for key, values in query.items():
        if key.lower() not in redirect_keys:
            continue
        for value in values:
            candidate = value.strip()
            # Mesmo valores relativos ou sem esquema podem representar um destino externo.
            # A allowlist prefere bloquear parâmetros de redirecionamento a tentar inferir
            # o destino remoto sem uma navegação de rede.
            if candidate:
                return True
    return False

def _is_product_path(marketplace: str, path: str, query: dict[str, list[str]]) -> bool:
    patterns: dict[str, tuple[str, ...]] = {
        "shopee": (
            r"/product/\d+/\d+/?$",
            r"-i\.\d+\.\d+(?:/|$)",
        ),
        "aliexpress": (r"/item/\d+\.html$",),
        "mercadolivre": (
            r"(?:^|/)MLB-?\d{6,}(?:-[^/]+)?(?:/|$)",
            r"(?:^|/)p/MLB-?\d{6,}(?:-[^/]+)?(?:/|$)",
        ),
        "amazon": (
            r"/dp/[a-z0-9]{10}/?$",
            r"/gp/product/[a-z0-9]{10}/?$",
            r"/gp/aw/d/[a-z0-9]{10}/?$",
        ),
        "magalu": (
            r"(?:^|/)p/[^/]+/?$",
            r"(?:^|/)produto/[^/]+/?$",
        ),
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
    if marketplace == "temu":
        if path == "/goods.html" and query.get("goods_id", [""])[0].isdigit():
            return True
    return any(re.search(pattern, path, flags=re.IGNORECASE) for pattern in patterns.get(marketplace, ()))
