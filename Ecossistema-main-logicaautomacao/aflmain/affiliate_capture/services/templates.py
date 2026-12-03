from __future__ import annotations

import random
import re
from string import Formatter

from django.db import transaction

from affiliate_capture.models import AffiliateCategory, AffiliateOfferTemplate, AffiliateTemplateRotation
from .default_templates import NATIVE_TEMPLATES

ALLOWED_FIELDS = {"product", "link", "price", "price_line", "promotion", "promotion_line"}
PRICE_RE = re.compile(r"(?i)R\$\s?\d{1,3}(?:\.\d{3})*(?:,\d{2})?|R\$\s?\d+(?:,\d{2})?")
PROMO_RE = re.compile(r"(?i)(cupom|desconto|\boff\b|frete gr[aá]tis|promo[cç][aã]o|oferta|economize|leve \d+|compre \d+)")
URL_RE = re.compile(r"(?i)https?://\S+")
HTML_RE = re.compile(r"<[^>]+>")


def ensure_defaults(owner):
    categories = {}
    for slug, name in (("cozinha", "Cozinha"), ("banheiro", "Banheiro"), ("sala", "Sala"), ("quarto", "Quarto"), ("garagem", "Garagem"), ("quintal", "Quintal"), ("acessorios", "Acessórios"), ("roupas", "Roupas")):
        category, _ = AffiliateCategory.objects.get_or_create(owner=owner, slug=slug, defaults={"name": name, "is_native": True, "enabled": True})
        categories[slug] = category
        for template_name, body in NATIVE_TEMPLATES[slug]:
            AffiliateOfferTemplate.objects.get_or_create(owner=owner, category=category, name=template_name, defaults={"body": body, "is_native": True, "active": True})
    return categories


def validate_template_body(body):
    try:
        fields = {field for _literal, field, _format, _conversion in Formatter().parse(body) if field}
    except ValueError as exc:
        raise ValueError(f"Sintaxe de template inválida: {exc}") from exc
    if not body.strip() or len(body) > 3500:
        raise ValueError("O template deve conter texto e ter no máximo 3.500 caracteres.")
    unsupported = fields - ALLOWED_FIELDS
    if unsupported:
        raise ValueError("Variáveis não permitidas: " + ", ".join(sorted(unsupported)))
    if "product" not in fields:
        raise ValueError("Todo template precisa conter {product}.")


def extract_offer_data(messages, candidates, results):
    raw_lines = []
    for message in messages:
        text = str(getattr(message, "message", None) or getattr(message, "text", None) or "")
        text = HTML_RE.sub("", text)
        raw_lines.extend(line.strip() for line in text.splitlines() if line.strip())
    clean_lines = []
    for line in raw_lines:
        line = URL_RE.sub("", line).strip(" \t-|•·")
        if line and line not in clean_lines:
            clean_lines.append(line)
    price_matches = [m.group(0).strip() for line in raw_lines for m in PRICE_RE.finditer(line)]
    price = price_matches[-1] if price_matches else ""
    promotion_lines = [line for line in clean_lines if PROMO_RE.search(line)]
    promotion = " | ".join(promotion_lines[:2])
    excluded = [line for line in clean_lines if PRICE_RE.search(line) or PROMO_RE.search(line)]
    title_candidates = [line for line in clean_lines if line not in excluded]
    product = title_candidates[0] if title_candidates else "Produto encontrado"
    if len(product) > 180:
        product = product[:177].rstrip() + "..."
    result_by_url = {r.original_url: r for r in results}
    links = []
    for candidate in candidates:
        result = result_by_url.get(candidate.url)
        url = result.affiliate_url if result and result.success and result.affiliate_url else candidate.url
        if url and url not in links:
            links.append(url)
    return {
        "product": product,
        "link": "\n".join(links),
        "price": price,
        "price_line": f"💰 Preço: {price}" if price else "",
        "promotion": promotion,
        "promotion_line": f"🎁 Promoção: {promotion}" if promotion else "",
    }


def render_offer(owner, category, messages, candidates, results):
    data = extract_offer_data(messages, candidates, results)
    templates = list(AffiliateOfferTemplate.objects.filter(owner=owner, category=category, active=True).order_by("pk"))
    if len(templates) < 2:
        parts = [data["product"]]
        if data["price_line"]:
            parts.append(data["price_line"])
        if data["promotion_line"]:
            parts.append(data["promotion_line"])
        if data["link"]:
            parts.append(data["link"])
        return "\n".join(parts)
    with transaction.atomic():
        rotation, _ = AffiliateTemplateRotation.objects.select_for_update().get_or_create(owner=owner, category=category)
        available = [t for t in templates if t.pk != rotation.last_template_id]
        selected = random.choice(available or templates)
        rotation.last_template = selected
        rotation.save(update_fields=["last_template", "updated_at"])
    lines = []
    for line in selected.body.splitlines():
        if not data["price"] and ("{price}" in line or "{price_line}" in line):
            continue
        if not data["promotion"] and ("{promotion}" in line or "{promotion_line}" in line):
            continue
        lines.append(line)
    return re.sub(r"\n[ \t]*\n(?:[ \t]*\n)+", "\n\n", "\n".join(lines).format(**data)).strip()
