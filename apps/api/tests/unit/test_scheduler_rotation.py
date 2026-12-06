"""Fetch scheduling.

A desk is fetched on its own Fetch frequency. When several desks are already
due, they start in groups, then the next group waits. That pause is never
longer than the shortest frequency among the desks that are waiting.
"""

from __future__ import annotations

import time
from datetime import timedelta
from types import SimpleNamespace

import pytest

from news_api.articles.application import queue
from news_api.channels.domain.theme import Channel
from news_api.platform.clock import utcnow


def make_channel(slug: str, *, interval: int | None = None, auto: bool = True) -> Channel:
    return Channel(
        id=slug,
        slug=slug,
        code=slug.upper(),
        name=slug,
        base_name=slug,
        tagline="",
        theme={},
        locales=["en"],
        disclaimers={},
        cta={},
        timezone="UTC",
        retention_days=30,
        enabled=True,
        fetch_interval_minutes=interval,
        auto_fetch_enabled=auto,
    )


class _Redis:
    def __init__(self) -> None:
        self.store: dict[str, str] = {}

    async def get(self, key: str) -> str | None:
        return self.store.get(key)

    async def set(self, key: str, value: str, **_: object) -> None:
        self.store[key] = value


class _Overrides:
    async def effective_int(self, _key: str, default: int) -> int:
        return default


@pytest.fixture(autouse=True)
def _isolated_rotation(monkeypatch: pytest.MonkeyPatch) -> _Redis:
    client = _Redis()

    async def fake_redis() -> _Redis:
        return client

    monkeypatch.setattr(queue, "get_redis", fake_redis)
    monkeypatch.setattr(queue, "overrides", _Overrides())
    return client


@pytest.mark.asyncio
async def test_every_due_desk_is_fetched_on_the_same_tick(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    channels = [make_channel(slug) for slug in ("a", "b", "c", "d")]
    started: list[str] = []

    async def fake_list_channels(*, enabled_only: bool = True) -> list[Channel]:
        assert enabled_only is True
        return channels

    async def fake_last_run(channel_id: str, *, trigger: str) -> dict[str, object]:
        assert trigger == "schedule"
        return {"started_at": utcnow() - timedelta(hours=48)}

    async def fake_active_run(channel_id: str) -> None:
        return None

    async def fake_create_run(channel_id: str, *, trigger: str, requested_by: str) -> str:
        assert trigger == "schedule"
        assert requested_by == "scheduler"
        started.append(channel_id)
        return f"run-{channel_id}"

    async def fake_enqueue(**kwargs: object) -> str:
        assert kwargs["trigger"] == "schedule"
        assert kwargs["run_id"] == f"run-{kwargs['industry']}"
        return "1-0"

    monkeypatch.setattr(queue, "list_channels", fake_list_channels)
    monkeypatch.setattr(queue, "last_run", fake_last_run)
    monkeypatch.setattr(queue, "active_run", fake_active_run)
    monkeypatch.setattr(queue, "create_run", fake_create_run)
    monkeypatch.setattr(queue, "enqueue", fake_enqueue)
    monkeypatch.setattr(
        queue,
        "get_settings",
        lambda: SimpleNamespace(refresh_interval_minutes=720),
    )

    assert await queue.scheduler_tick() == 4
    assert started == ["a", "b", "c", "d"]


@pytest.mark.asyncio
async def test_a_desk_with_a_run_already_active_waits(monkeypatch: pytest.MonkeyPatch) -> None:
    channels = [make_channel("busy"), make_channel("free")]
    started: list[str] = []

    async def fake_list_channels(*, enabled_only: bool = True) -> list[Channel]:
        return channels

    async def fake_last_run(channel_id: str, *, trigger: str) -> None:
        return None

    async def fake_active_run(channel_id: str) -> dict[str, str] | None:
        if channel_id == "busy":
            return {"id": "running"}
        return None

    async def fake_create_run(channel_id: str, *, trigger: str, requested_by: str) -> str:
        started.append(channel_id)
        return f"run-{channel_id}"

    async def fake_enqueue(**_: object) -> str:
        return "1-0"

    monkeypatch.setattr(queue, "list_channels", fake_list_channels)
    monkeypatch.setattr(queue, "last_run", fake_last_run)
    monkeypatch.setattr(queue, "active_run", fake_active_run)
    monkeypatch.setattr(queue, "create_run", fake_create_run)
    monkeypatch.setattr(queue, "enqueue", fake_enqueue)
    monkeypatch.setattr(
        queue,
        "get_settings",
        lambda: SimpleNamespace(refresh_interval_minutes=720),
    )

    assert await queue.scheduler_tick() == 1
    assert started == ["free"]


@pytest.mark.asyncio
async def test_a_crowd_of_due_desks_starts_in_groups(
    monkeypatch: pytest.MonkeyPatch, _isolated_rotation: _Redis
) -> None:
    channels = [make_channel(slug) for slug in ("a", "b", "c", "d")]
    started: list[str] = []

    async def fake_list_channels(*, enabled_only: bool = True) -> list[Channel]:
        return channels

    async def fake_last_run(channel_id: str, *, trigger: str) -> None:
        return None

    async def fake_active_run(channel_id: str) -> None:
        return None

    async def fake_create_run(channel_id: str, *, trigger: str, requested_by: str) -> str:
        started.append(channel_id)
        return f"run-{channel_id}"

    async def fake_enqueue(**_: object) -> str:
        return "1-0"

    monkeypatch.setattr(queue, "list_channels", fake_list_channels)
    monkeypatch.setattr(queue, "last_run", fake_last_run)
    monkeypatch.setattr(queue, "active_run", fake_active_run)
    monkeypatch.setattr(queue, "create_run", fake_create_run)
    monkeypatch.setattr(queue, "enqueue", fake_enqueue)
    monkeypatch.setattr(
        queue,
        "get_settings",
        lambda: SimpleNamespace(
            refresh_interval_minutes=720, ai_desks_per_tick=2, ai_rotation_minutes=60
        ),
    )

    assert await queue.scheduler_tick() == 2
    assert started == ["a", "b"]
    assert await queue.scheduler_tick() == 0
    _isolated_rotation.store[queue.ROTATION_KEY] = str(time.time() - 3600)
    assert await queue.scheduler_tick() == 2
    assert started == ["a", "b", "c", "d"]


@pytest.mark.asyncio
async def test_one_due_desk_is_not_held_for_the_group_pause(
    monkeypatch: pytest.MonkeyPatch, _isolated_rotation: _Redis
) -> None:
    """Its Fetch frequency has elapsed, and it is not part of a crowd."""
    channel = make_channel("solo", interval=60)
    started: list[str] = []

    async def fake_list_channels(*, enabled_only: bool = True) -> list[Channel]:
        return [channel]

    async def fake_last_run(channel_id: str, *, trigger: str) -> dict[str, object]:
        return {"started_at": utcnow() - timedelta(minutes=61)}

    async def fake_active_run(channel_id: str) -> None:
        return None

    async def fake_create_run(channel_id: str, *, trigger: str, requested_by: str) -> str:
        started.append(channel_id)
        return "run"

    async def fake_enqueue(**_: object) -> str:
        return "1-0"

    monkeypatch.setattr(queue, "list_channels", fake_list_channels)
    monkeypatch.setattr(queue, "last_run", fake_last_run)
    monkeypatch.setattr(queue, "active_run", fake_active_run)
    monkeypatch.setattr(queue, "create_run", fake_create_run)
    monkeypatch.setattr(queue, "enqueue", fake_enqueue)
    monkeypatch.setattr(
        queue,
        "get_settings",
        lambda: SimpleNamespace(
            refresh_interval_minutes=720, ai_desks_per_tick=2, ai_rotation_minutes=60
        ),
    )
    _isolated_rotation.store[queue.ROTATION_KEY] = str(time.time())

    assert await queue.scheduler_tick() == 1
    assert started == ["solo"]
