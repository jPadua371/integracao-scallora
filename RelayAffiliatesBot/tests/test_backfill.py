from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from app.core.backfill import HistoryGroup, select_latest_links
from app.core.models import LinkCandidate


def _group(key: str, seconds_ago: int, urls: list[str]) -> HistoryGroup:
    timestamp = datetime.now(timezone.utc) - timedelta(seconds=seconds_ago)
    candidates = [LinkCandidate(url, "shopee") for url in urls]
    return HistoryGroup(
        event_key=key,
        source_chat="source",
        messages=[SimpleNamespace(id=1)],
        candidates=candidates,
        timestamp=timestamp,
    )


def test_select_latest_links_across_sources_and_return_in_chronological_order():
    groups = [
        _group("older", 300, ["https://shopee.com.br/1", "https://shopee.com.br/2"]),
        _group("newest", 10, ["https://shopee.com.br/3"]),
        _group("middle", 100, ["https://shopee.com.br/4", "https://shopee.com.br/5"]),
    ]

    selected = select_latest_links(groups, limit=3)

    assert [item.group.event_key for item in selected] == ["middle", "newest"]
    assert sum(len(item.candidates) for item in selected) == 3
    assert [candidate.url for item in selected for candidate in item.candidates] == [
        "https://shopee.com.br/4",
        "https://shopee.com.br/5",
        "https://shopee.com.br/3",
    ]


def test_limit_keeps_all_links_from_the_message_that_crosses_the_boundary():
    groups = [
        _group(
            "multi-link-message",
            5,
            [
                "https://shopee.com.br/item-1",
                "https://shopee.com.br/item-2",
                "https://shopee.com.br/item-3",
            ],
        ),
        _group("older-message", 50, ["https://shopee.com.br/old"]),
    ]

    selected = select_latest_links(groups, limit=2)

    assert len(selected) == 1
    assert selected[0].group.event_key == "multi-link-message"
    assert [candidate.url for candidate in selected[0].candidates] == [
        "https://shopee.com.br/item-1",
        "https://shopee.com.br/item-2",
        "https://shopee.com.br/item-3",
    ]


def test_limit_must_be_positive():
    import pytest

    with pytest.raises(ValueError):
        select_latest_links([], limit=0)
