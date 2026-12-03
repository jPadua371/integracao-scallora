from pathlib import Path

import pytest

from app.core.pacing import DeliveryPacer, PostingPaceConfig, PostingPaceStore


@pytest.mark.asyncio
async def test_random_pacer_waits_inside_configured_range():
    waits = []
    pacer = DeliveryPacer(
        PostingPaceConfig(mode="random", minimum_seconds=5, maximum_seconds=17),
        sleep=lambda seconds: _record_wait(waits, seconds),
        uniform=lambda low, high: 11.5,
    )
    delay = await pacer.before_post()
    assert delay == 11.5
    assert waits == [11.5]


@pytest.mark.asyncio
async def test_no_delay_mode_does_not_sleep():
    waits = []
    pacer = DeliveryPacer(
        PostingPaceConfig(mode="none"),
        sleep=lambda seconds: _record_wait(waits, seconds),
    )
    assert await pacer.before_post() == 0
    assert waits == []


def test_pacing_config_is_persisted_and_loaded(tmp_path: Path):
    store = PostingPaceStore(tmp_path / "posting_preferences.json")
    config = PostingPaceConfig(mode="none")
    store.save(config)
    assert store.load() == config


def test_invalid_pacing_config_is_rejected():
    with pytest.raises(ValueError):
        PostingPaceConfig(mode="random", minimum_seconds=18, maximum_seconds=5).validate()


async def _record_wait(waits, seconds):
    waits.append(seconds)
