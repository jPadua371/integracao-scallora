from __future__ import annotations

import json
import logging
import random
import time
import re
import uuid
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from string import Formatter
from typing import Any, Callable

from app.categories import NATIVE_CATEGORIES

logger = logging.getLogger(__name__)

_ALLOWED_FIELDS = {"product", "link", "price", "price_line", "promotion", "promotion_line"}
_PRICE_RE = re.compile(r"(?i)R\$\s?\d{1,3}(?:\.\d{3})*(?:,\d{2})?|R\$\s?\d+(?:,\d{2})?")
_URL_RE = re.compile(r"(?i)https?://\S+")
_PROMO_RE = re.compile(r"(?i)(cupom|desconto|\boff\b|frete gr[aá]tis|promo[cç][aã]o|oferta|economize|leve \d+|compre \d+)")
_HTML_RE = re.compile(r"<[^>]+>")


@dataclass(frozen=True)
class OfferTemplate:
    template_id: str
    category: str
    name: str
    body: str
    builtin: bool = False


def _native_templates() -> dict[str, list[OfferTemplate]]:
    texts: dict[str, list[tuple[str, str]]] = {
        "cozinha": [
            ("Achado para sua cozinha", "🍳 Novo achado pra sua cozinha!\n{product}\n{price_line}\n{promotion_line}\n🛒 {link}"),
            ("Oferta de cozinha", "🥘 Olha essa oferta para a cozinha!\n{product}\n💰 {price}\n{promotion_line}\n🔗 {link}"),
            ("Dica para cozinhar", "👩‍🍳 Uma dica boa para sua cozinha:\n{product}\n{price_line}\n{promotion_line}\n👉 {link}"),
            ("Encontrado na cozinha", "✨ Encontramos esse item para a cozinha!\n{product}\n{price_line}\n{promotion_line}\n🛍️ {link}"),
            ("Novidade de cozinha", "🔥 Novidade para facilitar sua cozinha!\n{product}\n{price_line}\n{promotion_line}\n🔎 {link}"),
        ],
        "banheiro": [
            ("Achado para seu banheiro", "🛁 Novo achado pro seu banheiro!\n{product}\n{price_line}\n{promotion_line}\n🛒 {link}"),
            ("Oferta para banheiro", "🚿 Olha essa oferta para o banheiro!\n{product}\n💰 {price}\n{promotion_line}\n🔗 {link}"),
            ("Dica para banheiro", "✨ Uma descoberta para seu banheiro:\n{product}\n{price_line}\n{promotion_line}\n👉 {link}"),
            ("Encontrado para você", "🧼 Achado útil para o dia a dia!\n{product}\n{price_line}\n{promotion_line}\n🛍️ {link}"),
            ("Novidade de banheiro", "🔥 Oferta nova para o banheiro!\n{product}\n{price_line}\n{promotion_line}\n🔎 {link}"),
        ],
        "sala": [
            ("Achado para sua sala", "🛋️ Novo achado pra sua sala!\n{product}\n{price_line}\n{promotion_line}\n🛒 {link}"),
            ("Oferta para sala", "✨ Olha o que encontramos para sua sala!\n{product}\n💰 {price}\n{promotion_line}\n🔗 {link}"),
            ("Decoração e conforto", "🏡 Mais conforto para sua sala:\n{product}\n{price_line}\n{promotion_line}\n👉 {link}"),
            ("Encontrado para sua casa", "😍 Esse achado combina com sua sala!\n{product}\n{price_line}\n{promotion_line}\n🛍️ {link}"),
            ("Novidade para sala", "🔥 Uma novidade para renovar sua sala!\n{product}\n{price_line}\n{promotion_line}\n🔎 {link}"),
        ],
        "quarto": [
            ("Achado para seu quarto", "🛏️ Novo achado pro seu quarto!\n{product}\n{price_line}\n{promotion_line}\n🛒 {link}"),
            ("Oferta para quarto", "🌙 Olha essa oferta para deixar seu quarto melhor!\n{product}\n💰 {price}\n{promotion_line}\n🔗 {link}"),
            ("Conforto no quarto", "💤 Mais conforto para seu quarto:\n{product}\n{price_line}\n{promotion_line}\n👉 {link}"),
            ("Encontrado para descansar", "✨ Um achado para seu cantinho!\n{product}\n{price_line}\n{promotion_line}\n🛍️ {link}"),
            ("Novidade de quarto", "🔥 Novidade para o quarto!\n{product}\n{price_line}\n{promotion_line}\n🔎 {link}"),
        ],
        "garagem": [
            ("Achado para sua garagem", "🚗 Novo achado pra sua garagem!\n{product}\n{price_line}\n{promotion_line}\n🛒 {link}"),
            ("Ferramenta em oferta", "🧰 Olha essa oferta para sua garagem!\n{product}\n💰 {price}\n{promotion_line}\n🔗 {link}"),
            ("Dica para manutenção", "🔧 Um achado útil para manutenção:\n{product}\n{price_line}\n{promotion_line}\n👉 {link}"),
            ("Encontrado para oficina", "⚙️ Pode ser útil na sua oficina!\n{product}\n{price_line}\n{promotion_line}\n🛍️ {link}"),
            ("Novidade de garagem", "🔥 Oferta nova para garagem e ferramentas!\n{product}\n{price_line}\n{promotion_line}\n🔎 {link}"),
        ],
        "quintal": [
            ("Achado para seu quintal", "🌿 Novo achado pro seu quintal!\n{product}\n{price_line}\n{promotion_line}\n🛒 {link}"),
            ("Oferta para jardim", "🌻 Olha essa oferta para jardim e quintal!\n{product}\n💰 {price}\n{promotion_line}\n🔗 {link}"),
            ("Cuidando do quintal", "🪴 Um achado para cuidar do seu espaço:\n{product}\n{price_line}\n{promotion_line}\n👉 {link}"),
            ("Encontrado para área externa", "☀️ Ideia boa para sua área externa!\n{product}\n{price_line}\n{promotion_line}\n🛍️ {link}"),
            ("Novidade para jardim", "🔥 Novidade para jardim e quintal!\n{product}\n{price_line}\n{promotion_line}\n🔎 {link}"),
        ],
        "acessorios": [
            ("Achado de acessórios", "✨ Novo achado pra você!\n{product}\n{price_line}\n{promotion_line}\n🛒 {link}"),
            ("Acessório em oferta", "😍 Olha esse acessório em oferta!\n{product}\n💰 {price}\n{promotion_line}\n🔗 {link}"),
            ("Encontrado para completar", "💡 Um achado para completar seu dia a dia:\n{product}\n{price_line}\n{promotion_line}\n👉 {link}"),
            ("Novidade para você", "🔥 Encontramos uma novidade!\n{product}\n{price_line}\n{promotion_line}\n🛍️ {link}"),
            ("Dica de compra", "🔎 Vale conferir este achado!\n{product}\n{price_line}\n{promotion_line}\n{link}"),
        ],
        "roupas": [
            ("Achado de moda", "👕 Novo achado pra renovar o visual!\n{product}\n{price_line}\n{promotion_line}\n🛒 {link}"),
            ("Look em oferta", "👗 Olha essa oferta de moda!\n{product}\n💰 {price}\n{promotion_line}\n🔗 {link}"),
            ("Novidade no guarda-roupa", "🧥 Uma novidade para seu guarda-roupa:\n{product}\n{price_line}\n{promotion_line}\n👉 {link}"),
            ("Achado fashion", "✨ Encontramos esse achado fashion!\n{product}\n{price_line}\n{promotion_line}\n🛍️ {link}"),
            ("Oferta de roupas", "🔥 Oferta nova para seu estilo!\n{product}\n{price_line}\n{promotion_line}\n🔎 {link}"),
        ],
    }
    return {
        category: [
            OfferTemplate(f"native-{category}-{index}", category, name, body, True)
            for index, (name, body) in enumerate(items, 1)
        ]
        for category, items in texts.items()
    }


class TemplateStore:
    """Armazena templates personalizados e categorias extras; modelos nativos são imutáveis."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._custom_categories: dict[str, str] = {}
        self._custom_templates: list[OfferTemplate] = []
        self._enabled_categories: set[str] = {key for key, _label in NATIVE_CATEGORIES}
        try:
            self._load()
        except Exception:
            logger.exception("Arquivo de templates inválido; preservando cópia e carregando modelos nativos.")
            if self.path.exists():
                backup = self.path.with_name(f"{self.path.stem}.corrompido-{time.time_ns()}{self.path.suffix}.bak")
                try:
                    self.path.replace(backup)
                    logger.error("Cópia da configuração de templates preservada em %s", backup)
                except OSError:
                    logger.exception("Não foi possível preservar o arquivo de templates inválido.")
            self._custom_categories = {}
            self._custom_templates = []
            self._enabled_categories = {key for key, _label in NATIVE_CATEGORIES}

    def _load(self) -> None:
        if not self.path.exists():
            return
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        self._custom_categories = {
            str(key): str(label) for key, label in raw.get("custom_categories", {}).items()
        }
        enabled = raw.get("enabled_categories")
        if isinstance(enabled, list):
            self._enabled_categories = {str(key) for key in enabled}
        self._custom_templates = [
            OfferTemplate(
                template_id=str(item["template_id"]), category=str(item["category"]),
                name=str(item["name"]), body=str(item["body"]), builtin=False,
            )
            for item in raw.get("custom_templates", [])
        ]
        for template in self._custom_templates:
            validate_template_body(template.body)
            if template.category not in dict(NATIVE_CATEGORIES) and template.category not in self._custom_categories:
                raise ValueError(f"Categoria desconhecida no template {template.name!r}.")

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": 1,
            "custom_categories": self._custom_categories,
            "enabled_categories": sorted(self._enabled_categories),
            "custom_templates": [
                {"template_id": t.template_id, "category": t.category, "name": t.name, "body": t.body}
                for t in self._custom_templates
            ],
        }
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        try:
            temporary.chmod(0o600)
        except OSError:
            pass
        temporary.replace(self.path)

    def categories(self) -> dict[str, str]:
        return {**dict(NATIVE_CATEGORIES), **self._custom_categories}

    def is_enabled(self, category: str) -> bool:
        return category in self._enabled_categories

    def set_enabled(self, category: str, enabled: bool) -> None:
        if category not in self.categories():
            raise ValueError("Categoria não encontrada.")
        if enabled and len(self.templates_for(category)) < 2:
            raise ValueError(
                "Cadastre pelo menos dois templates nesta categoria para ativar a rotação sem repetição consecutiva."
            )
        if enabled:
            self._enabled_categories.add(category)
        else:
            self._enabled_categories.discard(category)
        self._save()

    def templates_for(self, category: str) -> list[OfferTemplate]:
        native = _native_templates().get(category, [])
        custom = [t for t in self._custom_templates if t.category == category]
        return [*native, *custom]

    def add_category(self, label: str) -> str:
        label = " ".join(label.strip().split())
        if not label:
            raise ValueError("Informe o nome da categoria.")
        normalized_label = unicodedata.normalize("NFKD", label).encode("ascii", "ignore").decode("ascii")
        slug = re.sub(r"[^a-z0-9]+", "_", normalized_label.lower()).strip("_")
        if not slug:
            raise ValueError("O nome da categoria precisa conter letras ou números.")
        if slug in self.categories():
            raise ValueError("Já existe uma categoria com esse nome.")
        self._custom_categories[slug] = label
        self._save()
        return slug

    def add_template(self, category: str, name: str, body: str) -> OfferTemplate:
        if category not in self.categories():
            raise ValueError("Selecione uma categoria existente.")
        name = name.strip()
        if not name:
            raise ValueError("Informe um nome para o template.")
        validate_template_body(body)
        template = OfferTemplate(uuid.uuid4().hex[:12], category, name, body.strip(), False)
        self._custom_templates.append(template)
        self._save()
        return template

    def remove_template(self, template_id: str) -> None:
        target = next((item for item in self._custom_templates if item.template_id == template_id), None)
        if target is None:
            raise ValueError("Somente templates personalizados podem ser removidos.")
        remaining = len(self.templates_for(target.category)) - 1
        if target.category in self._enabled_categories and remaining < 2:
            raise ValueError(
                "Desative a rotação desta categoria ou cadastre outro template antes de remover este; "
                "são necessários pelo menos dois para não repetir o anterior."
            )
        self._custom_templates = [t for t in self._custom_templates if t.template_id != template_id]
        self._save()


def validate_template_body(body: str) -> None:
    if not body.strip():
        raise ValueError("O conteúdo do template não pode ficar vazio.")
    try:
        fields = {field for _literal, field, _format, _conversion in Formatter().parse(body) if field}
    except ValueError as exc:
        raise ValueError(f"Sintaxe de template inválida: {exc}") from exc
    unsupported = fields - _ALLOWED_FIELDS
    if unsupported:
        raise ValueError("Variáveis não permitidas: " + ", ".join(sorted(unsupported)))
    if "product" not in fields:
        raise ValueError("Todo template precisa conter {product}.")
    if len(body) > 3500:
        raise ValueError("O template deve ter no máximo 3.500 caracteres.")


class OfferTemplateService:
    def __init__(self, store: TemplateStore, database: Any,
                 chooser: Callable[[list[OfferTemplate]], OfferTemplate] | None = None) -> None:
        self.store = store
        self.database = database
        self.chooser = chooser or random.choice

    def render(self, category: str, messages: list[Any], candidates: list[Any], results: list[Any]) -> str:
        data = extract_offer_data(messages, candidates, results)
        templates = self.store.templates_for(category) if self.store.is_enabled(category) else []
        last_id = self.database.get_last_template_id(category)
        available = [item for item in templates if item.template_id != last_id]
        selected = self.chooser(available) if available else None
        if selected is None:
            # Categoria criada sem modelo: fallback simples, mantendo o link clicável.
            pieces = [data["product"]]
            if data["price_line"]:
                pieces.append(data["price_line"])
            return "\n".join(pieces)
        self.database.set_last_template_id(category, selected.template_id)
        # Placeholders opcionais controlam a linha inteira: sem preço ou promoção,
        # removemos a linha para não deixar emojis/labels soltos (ex.: "💰 ").
        body_lines = selected.body.splitlines()
        filtered_lines = []
        for line in body_lines:
            if not data["price"] and ("{price}" in line or "{price_line}" in line):
                continue
            if not data["promotion"] and ("{promotion}" in line or "{promotion_line}" in line):
                continue
            filtered_lines.append(line)
        rendered = "\n".join(filtered_lines).format(**data).strip()
        rendered = re.sub(r"\n[ \t]*\n(?:[ \t]*\n)+", "\n\n", rendered)
        return rendered


def extract_offer_data(messages: list[Any], candidates: list[Any], results: list[Any]) -> dict[str, str]:
    raw_lines: list[str] = []
    for message in messages:
        text = str(getattr(message, "message", None) or getattr(message, "text", None) or "")
        text = _HTML_RE.sub("", text)
        raw_lines.extend(line.strip() for line in text.splitlines() if line.strip())

    clean_lines: list[str] = []
    for line in raw_lines:
        line = _URL_RE.sub("", line).strip(" \t-|•·")
        if line and line not in clean_lines:
            clean_lines.append(line)

    price_matches = [match.group(0).strip() for line in raw_lines for match in _PRICE_RE.finditer(line)]
    price = price_matches[-1] if price_matches else ""
    price_line = f"💰 Preço: {price}" if price else ""
    promotion_lines = [line for line in clean_lines if _PROMO_RE.search(line)]
    promotion = " | ".join(promotion_lines[:2])
    promotion_line = f"🎁 Promoção: {promotion}" if promotion else ""

    excluded = [line for line in clean_lines if _PRICE_RE.search(line) or _PROMO_RE.search(line)]
    title_candidates = [line for line in clean_lines if line not in excluded]
    product = title_candidates[0] if title_candidates else "Produto encontrado"
    if len(product) > 180:
        product = product[:177].rstrip() + "..."

    result_by_url = {item.original_url: item for item in results}
    links: list[str] = []
    for candidate in candidates:
        converted = result_by_url.get(candidate.url)
        url = converted.affiliate_url if converted and converted.success and converted.affiliate_url else candidate.url
        if url and url not in links:
            links.append(url)
    return {
        "product": product,
        "link": "\n".join(links),
        "price": price,
        "price_line": price_line,
        "promotion": promotion,
        "promotion_line": promotion_line,
    }
