from __future__ import annotations

import json

import pytest

from news_api.articles.infrastructure.repo import record_outbound_click
from news_api.cli import build_parser
from news_api.platform.db import execute, fetch_one
from news_api.sources.infrastructure.repo import record_fetch_stat, source_health
from tests.helpers import add_article, industry_id


async def _source(desk: str, name: str) -> str:
    row = await fetch_one(
        "INSERT INTO sources (industry_id, name, feed_url, language) "
        "VALUES (:desk, :name, :url, 'es') RETURNING id",
        {"desk": desk, "name": name, "url": f"https://example.org/{name}.xml"},
    )
    assert row
    return str(row["id"])


@pytest.mark.asyncio
async def test_source_health_counts_articles_and_fetch_days_once(clean_db) -> None:
    desk = await industry_id("logistics")
    source_id = await _source(desk, "multi-day")
    empty_id = await _source(desk, "unfetched")
    for suffix in ("-one", "-two"):
        article = await add_article(
            industry="logistics", language="es", source_id=source_id, canonical_suffix=suffix
        )
        assert await record_outbound_click(article["id"])

    await record_fetch_stat(source_id, status="ok", items=2, duration_ms=10)
    await execute(
        "UPDATE source_fetch_stats SET day = CURRENT_DATE - 1 WHERE source_id = :source_id",
        {"source_id": source_id},
    )
    await record_fetch_stat(source_id, status="http_304", items=0, duration_ms=20)

    rows = {str(row["id"]): row for row in await source_health(desk)}
    row = rows[source_id]
    assert (row["items_7d"], row["items_30d"], row["clicks_30d"]) == (2, 2, 2)
    assert (row["attempts_30d"], row["ok_30d"], row["avg_ms_30d"]) == (2, 2, 15)
    assert row["success_rate_30d"] == 1.0
    assert rows[empty_id]["attempts_30d"] == 0
    assert rows[empty_id]["success_rate_30d"] is None


@pytest.mark.asyncio
async def test_pilot_snapshot_reports_desk_and_language_click_counters(clean_db, capsys) -> None:
    source_id = await _source(await industry_id("logistics"), "pilot-snapshot")
    item = await add_article(industry="logistics", language="es", source_id=source_id)
    await add_article(industry="logistics", language="en", source_id=source_id)
    await add_article(industry="logistics", language="es", canonical_suffix="-no-source")
    assert await record_outbound_click(item["id"])

    args = build_parser().parse_args(["sources", "snapshot", "--industry", "logistics"])
    assert await args.func(args) == 0
    snapshot = json.loads(capsys.readouterr().out)
    assert snapshot["industry"] == "logistics" and snapshot["language"] == "es"
    assert snapshot["captured_at"]
    (row,) = snapshot["articles"]
    assert row["id"] == item["id"] and row["source_id"] == source_id
    assert row["outbound_clicks"] == 1 and row["status"] == "published"
    assert "source_text" not in row
