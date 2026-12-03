from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from app.core.models import LinkCandidate


@dataclass
class HistoryGroup:
    """Mensagem simples ou álbum da origem, com os links encontrados nele."""

    event_key: str
    source_chat: str
    messages: list[Any]
    candidates: list[LinkCandidate]
    timestamp: datetime


@dataclass
class SelectedHistoryGroup:
    group: HistoryGroup
    candidates: list[LinkCandidate]


def _timestamp_key(value: datetime) -> datetime:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def select_latest_links(groups: list[HistoryGroup], limit: int = 100) -> list[SelectedHistoryGroup]:
    """Seleciona os N links mais recentes considerando todas as origens em conjunto.

    A unidade de publicação e conversão é a mensagem/álbum. Se o limite cair no meio
    de uma mensagem com vários links, todos os links daquela mensagem entram no lote;
    assim nenhum link do post original fica sem tentativa de conversão/aviso.
    """
    if limit < 1:
        raise ValueError("O limite precisa ser maior que zero.")

    occurrences: list[tuple[float, int, int]] = []
    for group_index, group in enumerate(groups):
        timestamp = _timestamp_key(group.timestamp)
        for candidate_index, _candidate in enumerate(group.candidates):
            occurrences.append((timestamp, group_index, candidate_index))

    occurrences.sort(key=lambda item: (item[0], -item[1], -item[2]), reverse=True)
    chosen = occurrences[:limit]

    selected_group_indices = {group_index for _timestamp, group_index, _candidate_index in chosen}

    result: list[SelectedHistoryGroup] = []
    for group_index in sorted(
        selected_group_indices,
        key=lambda index: (_timestamp_key(groups[index].timestamp), index),
    ):
        group = groups[group_index]
        # Mantém o evento atômico: se um link do post entrou nos N mais recentes,
        # os demais links do mesmo post também são tratados, sem deixar links órfãos.
        result.append(SelectedHistoryGroup(group=group, candidates=list(group.candidates)))
    return result
