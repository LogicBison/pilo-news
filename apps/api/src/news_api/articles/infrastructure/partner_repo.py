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

PROCESSING_STATES = ("new", "parsed", "summarized", "ready", "partial")
SOURCE_TEXT_STATES = ("none", "pending", "ok", "blocked", "failed", "skipped")
# A request that has waited this long in the queue is given up on, with a reason.
QUEUE_MAX_AGE_HOURS = 24
MAX_ATTEMPTS = 4
ARTICLE_STATUSES = ("draft", "published", "hidden", "archived")

PROCESSING_SQL = """(CASE
    WHEN COALESCE(a.summary, '') <> '' AND COALESCE(a.content, '') <> '' THEN 'ready'
    WHEN COALESCE(a.summary, '') <> '' THEN 'summarized'
    WHEN a.coverage = 'partial' THEN 'partial'
    WHEN COALESCE(a.content, '') <> '' THEN 'parsed'
    ELSE 'new' END)"""

# Stored state, with an elapsed retention window reported as 'expired'.
SOURCE_TEXT_STATE_SQL = """(CASE WHEN a.source_text_status IS NULL THEN NULL
    WHEN a.source_text_expires_at <= now() THEN 'expired'
    ELSE a.source_text_status END)"""

LIST_COLUMNS = f"""
    a.id, i.slug AS industry, a.language, a.title, a.canonical_url, a.publisher,
    a.published_at, a.fetched_at, a.updated_at, a.status, a.summary_source,
    a.revision, a.source_id, a.score, a.coverage, {PROCESSING_SQL} AS processing,
    {SOURCE_TEXT_STATE_SQL} AS source_text_status
"""

DETAIL_COLUMNS = (
    LIST_COLUMNS
    + """, a.excerpt, a.summary, a.summary_language, a.content, a.content_updated_at,
    CASE WHEN a.source_text_expires_at > now() THEN a.source_text END AS source_text,
    a.source_text_error, a.source_text_attempts,
    CASE WHEN a.source_text_status = 'pending' THEN a.source_text_next_at END
        AS source_text_next_at,
    a.source_text_requested_at, a.source_text_origin, a.source_text_fetched_at,
    a.source_text_expires_at"""
)


@dataclass(frozen=True)
class ArticleFilter:
    industry: str | None = None
    language: str | None = None
    status: str | None = None
    processing: str | None = None
    source_text: str | None = None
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
    if filters.source_text == "none":
        clauses.append(f"({SOURCE_TEXT_STATE_SQL} IS NULL OR {SOURCE_TEXT_STATE_SQL} = 'expired')")
    elif filters.source_text:
        clauses.append(f"{SOURCE_TEXT_STATE_SQL} = :source_text")
        params["source_text"] = filters.source_text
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


def coverage_after_write(
    *, summary: str | None, content: str | None, has_full_text: bool
) -> str | None:
    """How this write sets coverage. None means leave the stored value.

    A summary write is ``saved``, the same as a finished article. A title
    write with no summary and no full text on file is ``partial``. A title
    correction of a story that already has text does not change coverage.
    """
    if summary is not None:
        return "saved"
    if content is not None or has_full_text:
        return None
    return "partial"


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
                        """
                        SELECT revision, language,
                               COALESCE(BTRIM(content), '') <> '' AS has_content,
                               (
                                   source_text_status = 'ok'
                                   AND source_text_expires_at > now()
                                   AND COALESCE(BTRIM(source_text), '') <> ''
                               ) AS has_source_text
                        FROM articles
                        WHERE id = CAST(:id AS uuid)
                        FOR UPDATE
                        """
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
        decided = coverage_after_write(
            summary=summary,
            content=content,
            has_full_text=bool(locked["has_content"] or locked["has_source_text"]),
        )
        if decided is not None:
            sets.append("coverage = :coverage")
            params["coverage"] = decided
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
    """Record a final outcome (text, refusal or give-up) and leave the queue."""
    async with session_scope() as session:
        await session.execute(
            text(
                """
                UPDATE articles SET
                    source_text = :text_value,
                    source_text_status = :status,
                    source_text_error = :error,
                    source_text_origin = 'page',
                    source_text_fetched_at = now(),
                    source_text_expires_at = now() + make_interval(days => :days),
                    source_text_requested_at = NULL,
                    source_text_next_at = NULL,
                    source_text_attempts = 0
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


async def enqueue_source_text(article_id: str) -> bool:
    """Ask for the page text. Idempotent: a request already waiting is left as it is."""
    row = await fetch_one(
        """
        UPDATE articles SET
            source_text = NULL, source_text_status = 'pending', source_text_error = NULL,
            source_text_origin = NULL, source_text_requested_at = now(),
            source_text_next_at = now(), source_text_attempts = 0,
            source_text_fetched_at = NULL,
            source_text_expires_at = now() + make_interval(hours => :hours)
        WHERE id = CAST(:id AS uuid) AND source_text_status IS DISTINCT FROM 'pending'
        RETURNING id
        """,
        {"id": article_id, "hours": QUEUE_MAX_AGE_HOURS},
    )
    return row is not None


async def claim_source_text(*, limit: int, article_id: str | None = None) -> list[dict[str, Any]]:
    """Take due requests. Rows are leased for five minutes so two workers never share one."""
    return await fetch_all(
        """
        WITH due AS (
            SELECT id FROM articles
            WHERE source_text_status = 'pending' AND source_text_next_at <= now()
              AND (CAST(:only AS uuid) IS NULL OR id = CAST(:only AS uuid))
            ORDER BY source_text_requested_at
            LIMIT :limit FOR UPDATE SKIP LOCKED
        )
        UPDATE articles a SET source_text_next_at = now() + interval '5 minutes'
        FROM due WHERE a.id = due.id
        RETURNING a.id, a.canonical_url, a.source_text_attempts AS attempts,
            a.source_text_requested_at AS requested_at,
            (SELECT s.licence_type FROM sources s WHERE s.id = a.source_id) AS licence_type,
            (SELECT COALESCE(s.allow_http, FALSE) FROM sources s WHERE s.id = a.source_id)
                AS allow_http
        """,
        {"limit": limit, "only": article_id},
    )


async def reschedule_source_text(
    article_id: str, *, delay_s: float, error: str | None, attempt: bool
) -> None:
    """Put a request back in the queue for later; `attempt` spends one of its tries."""
    async with session_scope() as session:
        await session.execute(
            text(
                """
                UPDATE articles SET
                    source_text_next_at = now() + make_interval(secs => :delay),
                    source_text_error = :error,
                    source_text_attempts = source_text_attempts + :spent
                WHERE id = CAST(:id AS uuid) AND source_text_status = 'pending'
                """
            ),
            {"id": article_id, "delay": delay_s, "error": error, "spent": 1 if attempt else 0},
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
