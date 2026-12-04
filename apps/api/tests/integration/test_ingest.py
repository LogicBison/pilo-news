from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from pathlib import Path

import pytest

from news_api.articles.application import ingest as ingest_module
from news_api.articles.domain.models import FeedItem, FetchOutcome
from news_api.articles.infrastructure.repo import create_run, get_run
from news_api.platform.db import fetch_all, fetch_one
from news_api.platform.errors import Conflict


async def _fake_available(self) -> bool:
    return True


async def _fake_fetch(source, **_kwargs):
    language = source.language
    return FetchOutcome(
        source.id,
        source.name,
        "ok",
        [
            FeedItem(
                title=(
                    "Regulador publica nuevas reglas de capital"
                    if language == "es"
                    else "Regulator publishes new capital rules"
                ),
                link=f"https://example.com/{source.id}/story",
                published_at=datetime.now(UTC),
                excerpt="A compliance change for professional readers.",
                publisher=source.name,
            )
        ],
    )


@pytest.mark.asyncio
async def test_migrations_are_idempotent() -> None:
    from news_api.platform.migrations import run_migrations

    applied = await run_migrations()
    assert applied == []
    row = await fetch_one("SELECT COUNT(*) AS total FROM schema_migrations")
    expected = len(list((Path(__file__).resolve().parents[2] / "migrations").glob("*.sql")))
    assert int(row["total"]) == expected


@pytest.mark.asyncio
async def test_ingest_partitions_languages_and_seeds(monkeypatch) -> None:
    monkeypatch.setattr(ingest_module, "fetch_source", _fake_fetch)
    run_id = await create_run(None, trigger="manual", status="queued")
    result = await ingest_module.run_ingest("legal", trigger="manual", run_id=run_id)
    assert result["status"] == "ok"
    assert result["stats"]["new"] >= 5

    rows = await fetch_all(
        """
        SELECT a.language, COUNT(*) AS total FROM articles a
        JOIN industries i ON i.id = a.industry_id
        WHERE i.slug = 'legal' GROUP BY a.language
        """
    )
    counts = {row["language"]: int(row["total"]) for row in rows}
    assert counts["en"] >= 3
    assert counts["es"] >= 2

    mixed = await fetch_one(
        """
        SELECT COUNT(*) AS total FROM articles a
        JOIN industries i ON i.id = a.industry_id
        WHERE i.slug = 'legal' AND a.language NOT IN ('en', 'es')
        """
    )
    assert int(mixed["total"]) == 0

    run = await get_run(run_id)
    assert run is not None
    assert run["status"] == "ok"
    expected_sources = await fetch_one(
        """
        SELECT COUNT(*) AS total FROM sources s
        JOIN industries i ON i.id = s.industry_id
        WHERE i.slug = 'legal' AND s.enabled = TRUE
        """
    )
    assert run["stats"]["feeds_polled"] == int(expected_sources["total"])
    assert "per_language" in run["stats"]


@pytest.mark.asyncio
async def test_second_ingest_does_not_duplicate(monkeypatch) -> None:
    monkeypatch.setattr(ingest_module, "fetch_source", _fake_fetch)
    first_run = await create_run(None, trigger="manual", status="queued")
    await ingest_module.run_ingest("legal", trigger="manual", run_id=first_run)
    first_count = await fetch_one("SELECT COUNT(*) AS total FROM articles")
    second_run = await create_run(None, trigger="manual", status="queued")
    second = await ingest_module.run_ingest("legal", trigger="manual", run_id=second_run)
    second_count = await fetch_one("SELECT COUNT(*) AS total FROM articles")
    assert int(first_count["total"]) == int(second_count["total"])
    assert second["stats"]["new"] == 0


@pytest.mark.asyncio
async def test_single_flight_lock_rejects_second_run(monkeypatch) -> None:
    started = asyncio.Event()
    release = asyncio.Event()

    async def slow_fetch(source, **kwargs):
        started.set()
        await release.wait()
        return await _fake_fetch(source, **kwargs)

    monkeypatch.setattr(ingest_module, "fetch_source", slow_fetch)
    first_run_id = await create_run(None, trigger="manual")
    first = asyncio.create_task(
        ingest_module.run_ingest("legal", trigger="manual", run_id=first_run_id)
    )
    await started.wait()
    run_id = await create_run(None, trigger="manual")
    with pytest.raises(Conflict):
        await ingest_module.run_ingest("legal", trigger="manual", run_id=run_id)
    release.set()
    await first


@pytest.mark.asyncio
async def test_channel_ai_switch_stops_every_model_call(monkeypatch, clean_db) -> None:
    """A desk with AI summaries off never reaches the provider, even when configured."""
    from news_api.channels.infrastructure import repo as channels_repo

    calls: list[str] = []

    async def fake_allowance(self, **_kwargs):
        return 7

    async def fake_summarize(self, **_kwargs):
        calls.append("summary")
        return "A regulator published rules. The change takes effect next quarter."

    async def fake_brief(self, **_kwargs):
        calls.append("brief")
        return "- one\n- two\n- three"

    async def fake_picks(self, **_kwargs):
        calls.append("picks")
        return None, []

    monkeypatch.setattr(ingest_module, "fetch_source", _fake_fetch)
    monkeypatch.setattr(ingest_module.AIClient, "available", _fake_available)
    monkeypatch.setattr(ingest_module.AIClient, "allowance", fake_allowance)
    monkeypatch.setattr(ingest_module.AIClient, "summarize", fake_summarize)
    monkeypatch.setattr(ingest_module.AIClient, "desk_brief", fake_brief)
    monkeypatch.setattr(ingest_module.AIClient, "pick_featured", fake_picks)
    await channels_repo.update_channel("legal", ai_summaries_enabled=False)

    run_id = await create_run(None, trigger="manual", status="queued")
    result = await ingest_module.run_ingest("legal", trigger="manual", run_id=run_id)

    assert result["stats"]["summary_budget"] == 0
    assert calls == []


@pytest.mark.asyncio
async def test_channel_ai_switch_on_uses_the_budget_allowance(monkeypatch, clean_db) -> None:
    from news_api.channels.infrastructure import repo as channels_repo

    calls: list[str] = []

    async def fake_allowance(self, **_kwargs):
        return 2

    async def fake_summarize(self, **_kwargs):
        calls.append("summary")
        return "A regulator published rules. The change takes effect next quarter."

    async def fake_brief(self, **_kwargs):
        return None

    async def fake_picks(self, **_kwargs):
        return None, []

    monkeypatch.setattr(ingest_module, "fetch_source", _fake_fetch)
    monkeypatch.setattr(ingest_module.AIClient, "available", _fake_available)
    monkeypatch.setattr(ingest_module.AIClient, "allowance", fake_allowance)
    monkeypatch.setattr(ingest_module.AIClient, "summarize", fake_summarize)
    monkeypatch.setattr(ingest_module.AIClient, "desk_brief", fake_brief)
    monkeypatch.setattr(ingest_module.AIClient, "pick_featured", fake_picks)
    await channels_repo.update_channel("legal", ai_summaries_enabled=True)

    run_id = await create_run(None, trigger="manual", status="queued")
    result = await ingest_module.run_ingest("legal", trigger="manual", run_id=run_id)

    assert result["stats"]["summary_budget"] == 2
    assert 1 <= len(calls) <= 2


def _title_feed(source_id: str, excerpt: str):
    async def fetch(incoming, **_kwargs):
        title = "Feed replaced the headline" if incoming.id == source_id else "Other feed title"
        return FetchOutcome(
            incoming.id,
            incoming.name,
            "ok",
            [
                FeedItem(
                    title=title,
                    link=f"https://example.com/{incoming.id}/story",
                    published_at=datetime.now(UTC),
                    excerpt=excerpt,
                    publisher=incoming.name,
                )
            ],
        )

    return fetch


@pytest.mark.asyncio
async def test_summary_keeps_the_received_title_on_every_channel(monkeypatch, client) -> None:
    """A received title stays the displayed title beside the AI summary."""
    from sqlalchemy import text

    from news_api.articles.domain.models import Candidate
    from news_api.articles.infrastructure.normalize import article_uuid, canonicalize_url
    from news_api.articles.infrastructure.repo import list_topics, upsert_article
    from news_api.channels.infrastructure.repo import get_channel
    from news_api.platform.clock import hours_ago
    from news_api.platform.db import session_scope
    from news_api.sources.infrastructure.repo import list_fetchable

    summary = "The regulator published the received headline. The rule takes effect in January."
    seen: list[str] = []

    async def fake_allowance(self, **_kwargs):
        return 30

    async def fake_summarize(self, **kwargs):
        seen.append(kwargs["title"])
        return summary

    async def fake_brief(self, **_kwargs):
        return None

    async def fake_picks(self, **_kwargs):
        return None, []

    monkeypatch.setattr(ingest_module.AIClient, "available", _fake_available)
    monkeypatch.setattr(ingest_module.AIClient, "allowance", fake_allowance)
    monkeypatch.setattr(ingest_module.AIClient, "summarize", fake_summarize)
    monkeypatch.setattr(ingest_module.AIClient, "desk_brief", fake_brief)
    monkeypatch.setattr(ingest_module.AIClient, "pick_featured", fake_picks)

    for industry in ("legal", "financial"):
        channel = await get_channel(industry, enabled_only=False)
        assert channel
        sources = await list_fetchable(language="en", industry_id=channel.id)
        assert sources, industry
        source = sources[0]
        keyword = ""
        for topic in await list_topics(channel.id):
            words = topic.keywords_for("en")
            if words:
                keyword = words[0]
                break
        assert keyword, industry
        excerpt = f"A note about {keyword} for professional readers."
        url = canonicalize_url(f"https://example.com/{source.id}/story")
        assert url
        article_id, _inserted = await upsert_article(
            Candidate(
                industry_id=channel.id,
                source_id=source.id,
                source_name=source.name,
                source_trust=source.trust,
                title="Received title",
                url=url,
                canonical_url=url,
                excerpt=excerpt,
                publisher=source.name,
                language="en",
                published_at=hours_ago(2),
                article_id=article_uuid(source.id, url, "Received title"),
                score=1.0,
            )
        )
        async with session_scope() as session:
            await session.execute(
                text(
                    "UPDATE articles SET partner_updated_at = now() " "WHERE id = CAST(:id AS uuid)"
                ),
                {"id": article_id},
            )

        async def only_this_source(held=source, **_kwargs):
            return [held]

        monkeypatch.setattr(ingest_module, "fetch_source", _title_feed(source.id, excerpt))
        monkeypatch.setattr(ingest_module, "list_fetchable", only_this_source)
        seen.clear()
        run_id = await create_run(None, trigger="manual", status="queued")
        result = await ingest_module.run_ingest(industry, trigger="manual", run_id=run_id)
        assert result["status"] == "ok"
        assert "Received title" in seen
        assert "Feed replaced the headline" not in seen

        detail = await client.get(f"/v1/news/{article_id}?industry={industry}&locale=en")
        assert detail.status_code == 200
        body = detail.json()["data"]
        assert body["title"] == "Received title"
        assert body["summary"] == summary
