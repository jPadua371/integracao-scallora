"""Parser da saída textual do coletor Mercado Livre, incluindo reais e centavos."""
from decimal import Decimal, InvalidOperation
import re

_RESULT = re.compile(
    r"(?m)^\s*(\d+)\.\s*(.*?)\r?\n\s*Preço:\s*(.*?)\r?\n\s*Link:\s*(https?://\S+)",
    re.IGNORECASE,
)


def parse_brazilian_price(value: str):
    """Converte R$ 1.234,56 para Decimal('1234.56'); não estima centavos ausentes."""
    text = str(value or "").strip().replace("R$", "").replace("\xa0", "").replace(" ", "")
    if not text or "indisponível" in text.lower():
        return None
    if "," in text:
        text = text.replace(".", "").replace(",", ".")
    else:
        # A fração extraída pelo site pode conter pontos de milhar; não são centavos.
        text = text.replace(".", "")
    try:
        result = Decimal(text).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return None
    return result if result.is_finite() and result >= 0 else None


def parse_results(output: str):
    """Retorna tuplas (nome, preço Decimal ou None, URL), sem arredondar valor parcial."""
    parsed = []
    for _, name, price_text, url in _RESULT.findall(output or ""):
        parsed.append((name.strip(), parse_brazilian_price(price_text), url.strip()))
    return parsed
