from __future__ import annotations

import re
from typing import Iterable

from app.core.models import LinkCandidate
from app.links.catalog import identify_direct_product_marketplace

URL_RE = re.compile(r"(?i)\bhttps?://[^\s<>\"']+")
TRAILING_PUNCTUATION = ".,;:!?)]}»”'\""


def clean_url(value: str) -> str:
    return value.strip().rstrip(TRAILING_PUNCTUATION)


def inspect_message_links(messages: Iterable[object]) -> tuple[list[LinkCandidate], list[str]]:
    """Retorna links diretos de produto e URLs rejeitadas encontradas na mensagem.

    Uma publicação é elegível somente quando possui pelo menos um link direto de produto
    e não contém URLs adicionais fora da allowlist. Isso evita que um post elegível carregue
    junto um encurtador particular do grupo ou um destino externo não verificado.
    """
    found: dict[str, LinkCandidate] = {}
    rejected: list[str] = []
    seen_urls: set[str] = set()

    for message in messages:
        body = getattr(message, "message", None) or getattr(message, "text", None) or ""
        for match in URL_RE.findall(body):
            _inspect_one(found, rejected, seen_urls, match, "text")

        for entity in getattr(message, "entities", None) or []:
            hidden_url = getattr(entity, "url", None)
            if hidden_url:
                _inspect_one(found, rejected, seen_urls, hidden_url, "text_url")

        markup = getattr(message, "reply_markup", None)
        for row in getattr(markup, "rows", None) or []:
            for button in getattr(row, "buttons", None) or []:
                button_url = getattr(button, "url", None)
                if button_url:
                    _inspect_one(found, rejected, seen_urls, button_url, "button")

    return list(found.values()), rejected


def extract_from_messages(messages: Iterable[object]) -> list[LinkCandidate]:
    """Compatibilidade: retorna somente os candidatos que cumprem a allowlist direta."""
    candidates, _rejected = inspect_message_links(messages)
    return candidates


def _inspect_one(
    target: dict[str, LinkCandidate],
    rejected: list[str],
    seen_urls: set[str],
    raw: str,
    source: str,
) -> None:
    url = clean_url(str(raw))
    if not url or url in seen_urls:
        return
    seen_urls.add(url)
    marketplace = identify_direct_product_marketplace(url)
    if marketplace:
        target.setdefault(url, LinkCandidate(url=url, marketplace=marketplace, source=source))
    else:
        rejected.append(url)
