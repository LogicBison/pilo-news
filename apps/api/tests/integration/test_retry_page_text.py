"""Re-queue only recent pages that failed because no text was extracted."""

from __future__ import annotations

import pytest

from news_api.articles.application.source_text import requeue_unextracted_pages
from news_api.articles.infrastructure.page_fetcher import NO_ARTICLE_TEXT
from news_api.platform.clock import days_ago
from news_api.platform.db import execute, fetch_one
from tests.helpers import add_article


async def _fail(article_id: str, error: str) -> None:
    await execute(
        """
        UPDATE articles
        SET source_text_status = 'failed', source_text_error = :error,
            source_text_expires_at = now() + interval '7 days'
        WHERE id = CAST(:id AS uuid)
        """,
        {"id": article_id, "error": error},
    )


async def _status(article_id: str) -> str | None:
    row = await fetch_one(
        "SELECT source_text_status FROM articles WHERE id = CAST(:id AS uuid)",
        {"id": article_id},
    )
    return None if row is None else row["source_text_status"]


@pytest.mark.asyncio
async def test_only_recent_empty_pages_are_requeued(clean_db) -> None:
    empty = await add_article(
        title="Empty page that still has a story",
        canonical_suffix="-empty",
    )
    walled = await add_article(title="Login wall story", canonical_suffix="-wall")
    old = await add_article(
        title="Old empty page",
        canonical_suffix="-old",
        published_at=days_ago(30),
    )
    await _fail(empty["id"], NO_ARTICLE_TEXT)
    await _fail(walled["id"], "publisher login wall")
    await _fail(old["id"], NO_ARTICLE_TEXT)

    preview = await requeue_unextracted_pages(days=7, apply=False)
    assert preview["matched"] == 1
    assert preview["queued"] == 0
    assert await _status(empty["id"]) == "failed"

    applied = await requeue_unextracted_pages(days=7, apply=True)
    assert applied["queued"] == 1
    assert await _status(empty["id"]) == "pending"
    assert await _status(walled["id"]) == "failed"
    assert await _status(old["id"]) == "failed"
