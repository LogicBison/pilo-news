"""Partner article API persistence.

The processing state is derived, never stored:

    new         no content, no summary
    parsed      content written back, no summary yet
    summarized  summary present (AI, editor or partner), no content
    ready       content and summary both present
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import text

from news_api.platform.db import fetch_all, fetch_one, session_scope
from news_api.platform.errors import Conflict, NotFound

PROCESSING_STATES = ("new", "parsed", "summarized", "ready")
ARTICLE_STATUSES = ("draft", "published", "hidden", "archived")

PROCESSING_SQL = """(CASE
    WHEN COALESCE(a.content, '') <> '' AND COALESCE(a.summary, '') <> '' THEN 'ready'
    WHEN COALESCE(a.content, '') <> '' THEN 'parsed'
    WHEN COALESCE(a.summary, '') <> '' THEN 'summarized'
    ELSE 'new' END)"""

LIST_COLUMNS = f"""
    a.id, i.slug AS industry, a.language, a.title, a.canonical_url, a.publisher,
    a.published_at, a.fetched_at, a.updated_at, a.status, a.summary_source,
    a.revision, a.source_id, a.score, {PROCESSING_SQL} AS processing
"""

DETAIL_COLUMNS = (
    LIST_COLUMNS
    + """, a.excerpt, a.summary, a.summary_language, a.content, a.content_updated_at,
    CASE WHEN a.source_text_expires_at > now() THEN a.source_text END AS source_text,
    CASE WHEN a.source_text_status IS NULL THEN NULL
         WHEN a.source_text_expires_at <= now() THEN 'expired'
         ELSE a.source_text_status END AS source_text_status,
    a.source_text_error, a.source_text_fetched_at, a.source_text_expires_at"""
)


@dataclass(frozen=True)
class ArticleFilter:
    industry: str | None = None
    language: str | None = None
    status: str | None = None
    processing: str | None = None
    publisher: str | None = None
    source_id: str | None = None
    query: str | None = None
    published_from: datetime | None = None
    published_to: datetime | None = None
    updated_since: datetime | None = None


def _where(filters: ArticleFilter) -> tuple[str, dict[str, Any]]:
    clauses: list[str] = []
    params: dict[str, Any] = {}
    if filters.industry:
        clauses.append("i.slug = :industry")
        params["industry"] = filters.industry
    if filters.language:
        clauses.append("a.language = :language")
        params["language"] = filters.language
    if filters.status:
        clauses.append("a.status = :status")
        params["status"] = filters.status
    if filters.processing:
        clauses.append(f"{PROCESSING_SQL} = :processing")
        params["processing"] = filters.processing
    if filters.publisher:
        clauses.append("lower(a.publisher) = lower(:publisher)")
        params["publisher"] = filters.publisher
    if filters.source_id:
        clauses.append("a.source_id = CAST(:source_id AS uuid)")
        params["source_id"] = filters.source_id
    if filters.query:
        clauses.append("a.search_vector @@ plainto_tsquery('simple', :query)")
        params["query"] = filters.query
    if filters.published_from:
        clauses.append("a.published_at >= :published_from")
        params["published_from"] = filters.published_from
    if filters.published_to:
        clauses.append("a.published_at < :published_to")
        params["published_to"] = filters.published_to
    if filters.updated_since:
        clauses.append("a.updated_at > :updated_since")
        params["updated_since"] = filters.updated_since
    return (" AND ".join(clauses) if clauses else "TRUE"), params


async def list_articles(
    filters: ArticleFilter,
    *,
    limit: int,
    after: tuple[datetime, str] | None,
) -> list[dict[str, Any]]:
    """Oldest-updated first, keyset-paged, so a poller can walk changes in order."""
    where, params = _where(filters)
    if after:
        where += " AND (a.updated_at, a.id) > (:after_ts, CAST(:after_id AS uuid))"
        params["after_ts"], params["after_id"] = after
    params["limit"] = limit
    return await fetch_all(
        f"""
        SELECT {LIST_COLUMNS}
        FROM articles a JOIN industries i ON i.id = a.industry_id
        WHERE {where}
        ORDER BY a.updated_at, a.id
        LIMIT :limit
        """,
        params,
    )


async def count_by_processing(filters: ArticleFilter) -> dict[str, int]:
    where, params = _where(filters)
    rows = await fetch_all(
        f"""
        SELECT {PROCESSING_SQL} AS processing, COUNT(*) AS total
        FROM articles a JOIN industries i ON i.id = a.industry_id
        WHERE {where}
        GROUP BY 1
        """,
        params,
    )
    counts = dict.fromkeys(PROCESSING_STATES, 0)
    for row in rows:
        counts[str(row["processing"])] = int(row["total"])
    return counts


async def get_article(article_id: str) -> dict[str, Any] | None:
    return await fetch_one(
        f"""
        SELECT {DETAIL_COLUMNS}
        FROM articles a JOIN industries i ON i.id = a.industry_id
        WHERE a.id = CAST(:id AS uuid)
        """,
        {"id": article_id},
    )


async def write_back(
    article_id: str,
    *,
    title: str | None,
    content: str | None,
    summary: str | None,
    summary_language: str | None,
    expected_revision: int | None,
) -> dict[str, Any]:
    """Apply a partner write atomically; the row lock makes `expected_revision` exact."""
    async with session_scope() as session:
        locked = (
            (
                await session.execute(
                    text(
                        "SELECT revision, language FROM articles "
                        "WHERE id = CAST(:id AS uuid) FOR UPDATE"
                    ),
                    {"id": article_id},
                )
            )
            .mappings()
            .first()
        )
        if not locked:
            raise NotFound("Article not found.")
        if expected_revision is not None and int(locked["revision"]) != expected_revision:
            raise Conflict(
                f"Article revision is {locked['revision']}, expected {expected_revision}."
            )
        sets = ["revision = revision + 1", "partner_updated_at = now()", "updated_at = now()"]
        params: dict[str, Any] = {"id": article_id}
        if title is not None:
            sets.append("title = :title")
            params["title"] = title
        if content is not None:
            sets += ["content = :content", "content_updated_at = now()"]
            params["content"] = content
        if summary is not None:
            sets += [
                "summary = :summary",
                "summary_source = 'partner'",
                "summary_language = :summary_language",
                "summary_version = summary_version + 1",
            ]
            params["summary"] = summary
            params["summary_language"] = summary_language or locked["language"]
        await session.execute(
            text(f"UPDATE articles SET {', '.join(sets)} WHERE id = CAST(:id AS uuid)"),
            params,
        )
    row = await get_article(article_id)
    if not row:
        raise NotFound("Article not found.")
    return row


async def source_text_context(article_id: str) -> dict[str, Any] | None:
    """What a fetch needs: the page URL, the source's licence and cached state."""
    return await fetch_one(
        """
        SELECT a.id, a.canonical_url, a.source_text_status AS status,
               a.source_text_expires_at AS expires_at,
               (a.source_text_expires_at > now()) AS fresh,
               s.licence_type, COALESCE(s.allow_http, FALSE) AS allow_http
        FROM articles a LEFT JOIN sources s ON s.id = a.source_id
        WHERE a.id = CAST(:id AS uuid)
        """,
        {"id": article_id},
    )


async def store_source_text(
    article_id: str, *, status: str, text_value: str | None, error: str | None, ttl_days: int
) -> None:
    async with session_scope() as session:
        await session.execute(
            text(
                """
                UPDATE articles SET
                    source_text = :text_value,
                    source_text_status = :status,
                    source_text_error = :error,
                    source_text_fetched_at = now(),
                    source_text_expires_at = now() + make_interval(days => :days)
                WHERE id = CAST(:id AS uuid)
                """
            ),
            {
                "id": article_id,
                "status": status,
                "text_value": text_value,
                "error": error,
                "days": ttl_days,
            },
        )


async def purge_expired_source_text() -> int:
    """Delete fetched text past its expiry. Returns the number of articles cleared."""
    async with session_scope() as session:
        result = await session.execute(
            text(
                """
                UPDATE articles SET source_text = NULL
                WHERE source_text IS NOT NULL AND source_text_expires_at <= now()
                """
            )
        )
        return int(getattr(result, "rowcount", 0) or 0)
