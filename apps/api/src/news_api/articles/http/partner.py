"""Partner article API: list, read and write back articles with an API key.

Server-to-server. Every route needs an `X-API-Key` holding `articles:read`
(reads) or `articles:write` (PATCH). Content is never exposed on public routes.
"""

from __future__ import annotations

import base64
import binascii
import json
import uuid
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field, field_validator

from news_api.articles.application import source_text as queue
from news_api.articles.infrastructure import partner_repo as repo
from news_api.dependencies import partner_access, reject_unknown_query
from news_api.editorial.infrastructure.repo import record_audit
from news_api.platform.errors import InvalidCursor, InvalidQuery, NotFound, ValidationProblem

router = APIRouter(prefix="/v1/partner/articles", tags=["partner"])

read_access = Depends(partner_access("articles:read"))
write_access = Depends(partner_access("articles:write"))

LIST_PARAMS = {
    "industry",
    "language",
    "status",
    "processing",
    "source_text",
    "publisher",
    "source_id",
    "q",
    "published_from",
    "published_to",
    "updated_since",
    "limit",
    "cursor",
}
COUNT_PARAMS = LIST_PARAMS - {"limit", "cursor"}
MAX_LIMIT = 100
DEFAULT_LIMIT = 50
MAX_CONTENT = 500_000
MAX_SUMMARY = 4_000
MAX_TITLE = 500
MAX_EXCERPT = 4_000


def _timestamp(request: Request, name: str) -> datetime | None:
    raw = request.query_params.get(name)
    if not raw:
        return None
    try:
        value = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as exc:
        raise InvalidQuery(f"{name} must be an ISO-8601 timestamp.") from exc
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _choice(request: Request, name: str, allowed: tuple[str, ...]) -> str | None:
    value = request.query_params.get(name)
    if value is None or value == "":
        return None
    if value not in allowed:
        raise InvalidQuery(f"{name} must be one of: {', '.join(allowed)}.")
    return value


def _filters(request: Request) -> repo.ArticleFilter:
    params = request.query_params
    query = (params.get("q") or "").strip() or None
    if query is not None and not 3 <= len(query) <= 64:
        raise InvalidQuery("q must be between 3 and 64 characters.")
    source_id = params.get("source_id") or None
    if source_id:
        try:
            uuid.UUID(source_id)
        except ValueError as exc:
            raise InvalidQuery("source_id must be a UUID.") from exc
    language = params.get("language") or None
    if language is not None and language not in {"en", "es"}:
        raise InvalidQuery("language must be one of: en, es.")
    return repo.ArticleFilter(
        industry=params.get("industry") or None,
        language=language,
        status=_choice(request, "status", repo.ARTICLE_STATUSES),
        processing=_choice(request, "processing", repo.PROCESSING_STATES),
        source_text=_choice(request, "source_text", repo.SOURCE_TEXT_STATES),
        publisher=params.get("publisher") or None,
        source_id=source_id,
        query=query,
        published_from=_timestamp(request, "published_from"),
        published_to=_timestamp(request, "published_to"),
        updated_since=_timestamp(request, "updated_since"),
    )


def _limit(request: Request) -> int:
    raw = request.query_params.get("limit")
    if raw is None:
        return DEFAULT_LIMIT
    try:
        value = int(raw)
    except ValueError as exc:
        raise InvalidQuery("limit must be an integer.") from exc
    if not 1 <= value <= MAX_LIMIT:
        raise InvalidQuery(f"limit must be between 1 and {MAX_LIMIT}.")
    return value


def encode_cursor(updated_at: datetime, article_id: str) -> str:
    raw = json.dumps({"v": 1, "u": updated_at.astimezone(UTC).isoformat(), "i": article_id})
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")


def decode_cursor(value: str | None) -> tuple[datetime, str] | None:
    if not value:
        return None
    if len(value) > 512:
        raise InvalidCursor("Cursor is too long.")
    try:
        payload = json.loads(base64.urlsafe_b64decode(value + "=" * (-len(value) % 4)))
        if payload.get("v") != 1:
            raise ValueError("version")
        stamp = datetime.fromisoformat(str(payload["u"]))
        article_id = str(uuid.UUID(str(payload["i"])))
    except (binascii.Error, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise InvalidCursor("Cursor is malformed.") from exc
    return (stamp if stamp.tzinfo else stamp.replace(tzinfo=UTC)), article_id


def _iso(value: Any) -> str | None:
    return value.astimezone(UTC).isoformat() if isinstance(value, datetime) else None


def article_dto(row: dict[str, Any], *, detail: bool = False) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": str(row["id"]),
        "industry": row["industry"],
        "language": row["language"],
        "title": row["title"],
        "title_og": row.get("title_og") or row["title"],
        "excerpt": row.get("excerpt"),
        "excerpt_og": row.get("excerpt_og")
        if row.get("excerpt_og") is not None
        else row.get("excerpt"),
        "url": row["canonical_url"],
        "publisher": row["publisher"],
        "published_at": _iso(row["published_at"]),
        "fetched_at": _iso(row["fetched_at"]),
        "updated_at": _iso(row["updated_at"]),
        "status": row["status"],
        "processing": row["processing"],
        "source_text_status": row["source_text_status"],
        "summary_source": row["summary_source"],
        "source_id": str(row["source_id"]) if row["source_id"] else None,
        "revision": int(row["revision"]),
        "score": round(float(row["score"]), 4),
        "coverage": row.get("coverage"),
    }
    if detail:
        data.update(
            summary=row["summary"],
            summary_language=row["summary_language"],
            content=row["content"],
            content_updated_at=_iso(row["content_updated_at"]),
            source_text=row["source_text"],
            source_text_error=row["source_text_error"],
            source_text_origin=row["source_text_origin"],
            source_text_attempts=int(row["source_text_attempts"]),
            source_text_requested_at=_iso(row["source_text_requested_at"]),
            source_text_next_attempt_at=_iso(row["source_text_next_at"]),
            source_text_fetched_at=_iso(row["source_text_fetched_at"]),
            source_text_expires_at=_iso(row["source_text_expires_at"]),
        )
    return data


def _article_uuid(article_id: str) -> str:
    try:
        return str(uuid.UUID(article_id))
    except ValueError as exc:
        raise NotFound("Article not found.") from exc


@router.get("", dependencies=[read_access])
async def list_articles(request: Request) -> Any:
    reject_unknown_query(request, LIST_PARAMS)
    limit = _limit(request)
    rows = await repo.list_articles(
        _filters(request), limit=limit + 1, after=decode_cursor(request.query_params.get("cursor"))
    )
    page, more = rows[:limit], len(rows) > limit
    next_cursor = (
        encode_cursor(page[-1]["updated_at"], str(page[-1]["id"])) if more and page else None
    )
    return {
        "data": [article_dto(row) for row in page],
        "meta": {"count": len(page), "next_cursor": next_cursor},
    }


@router.get("/counts", dependencies=[read_access])
async def article_counts(request: Request) -> Any:
    reject_unknown_query(request, COUNT_PARAMS)
    counts = await repo.count_by_processing(_filters(request))
    return {"data": {**counts, "total": sum(counts.values())}}


@router.get("/{article_id}", dependencies=[read_access])
async def get_article(article_id: str, response: Response) -> Any:
    row = await repo.get_article(_article_uuid(article_id))
    if not row:
        raise NotFound("Article not found.")
    response.headers["ETag"] = f'"{row["revision"]}"'
    response.headers["Cache-Control"] = "no-store"
    return {"data": article_dto(row, detail=True)}


def _clean(value: str | None, *, limit: int, field: str) -> str | None:
    if value is None:
        return None
    if "\x00" in value:
        raise ValueError(f"{field} must not contain NUL characters")
    value = value.strip()
    if not value:
        raise ValueError(f"{field} must not be empty")
    if len(value) > limit:
        raise ValueError(f"{field} is longer than {limit} characters")
    return value


class ArticleWrite(BaseModel):
    """Fields a partner may write. Omitted fields are left untouched."""

    model_config = {"extra": "forbid"}

    title: str | None = None
    excerpt: str | None = None
    content: str | None = None
    summary: str | None = None
    summary_language: Annotated[str | None, Field(pattern="^(en|es)$")] = None
    expected_revision: Annotated[int | None, Field(ge=1)] = None

    @field_validator("title")
    @classmethod
    def _title(cls, value: str | None) -> str | None:
        return _clean(value, limit=MAX_TITLE, field="title")

    @field_validator("excerpt")
    @classmethod
    def _excerpt(cls, value: str | None) -> str | None:
        return _clean(value, limit=MAX_EXCERPT, field="excerpt")

    @field_validator("content")
    @classmethod
    def _content(cls, value: str | None) -> str | None:
        return _clean(value, limit=MAX_CONTENT, field="content")

    @field_validator("summary")
    @classmethod
    def _summary(cls, value: str | None) -> str | None:
        return _clean(value, limit=MAX_SUMMARY, field="summary")


@router.patch("/{article_id}", dependencies=[write_access])
async def write_article(
    article_id: str, payload: ArticleWrite, request: Request, response: Response
) -> Any:
    if (
        payload.title is None
        and payload.excerpt is None
        and payload.content is None
        and payload.summary is None
    ):
        raise ValidationProblem("Send at least one of title, excerpt, content or summary.")
    if payload.summary_language and payload.summary is None:
        raise ValidationProblem("summary_language needs a summary.")
    key = request.state.api_key
    row = await repo.write_back(
        _article_uuid(article_id),
        title=payload.title,
        excerpt=payload.excerpt,
        content=payload.content,
        summary=payload.summary,
        summary_language=payload.summary_language,
        expected_revision=payload.expected_revision,
    )
    await record_audit(
        actor=f"api-key:{key['label']}",
        action="article.partner_write",
        entity="article",
        entity_id=str(row["id"]),
        payload={
            "key_prefix": key["key_prefix"],
            "fields": [
                name
                for name in ("title", "excerpt", "content", "summary")
                if getattr(payload, name)
            ],
            "revision": int(row["revision"]),
            "processing": row["processing"],
        },
    )
    response.headers["ETag"] = f'"{row["revision"]}"'
    response.headers["Cache-Control"] = "no-store"
    return {"data": article_dto(row, detail=True)}


@router.post("/{article_id}/source-text", dependencies=[write_access])
async def fetch_source_text(
    article_id: str,
    request: Request,
    response: Response,
    refresh: bool = False,
    defer: bool = False,
) -> Any:
    """Ask for the article page text, for the processing worker only.

    The text is kept for the retention window (never published), and each page is
    downloaded at most once. Outcomes:

    * ``200`` with `source_text_status` `ok`, `blocked` (robots or the publisher said
      no), `skipped` (headline-only licence) or `failed` (gave up, with a reason);
    * ``202`` with `pending`: queued behind the host's pacing. Read the article (or
      list with `source_text=ok`) later; `Retry-After` and
      `source_text_next_attempt_at` say when the next try is due.

    A fresh result is returned from storage; `refresh=true` asks again. By default
    one download is tried right away; `defer=true` only queues the request.
    """
    reject_unknown_query(request, {"refresh", "defer"})
    target = _article_uuid(article_id)
    context = await repo.source_text_context(target)
    if not context:
        raise NotFound("Article not found.")
    state = context["status"]
    cached = bool(context["fresh"]) and state in ("ok", "blocked", "skipped", "failed", "pending")
    # A give-up is final until it is asked for again on purpose.
    wanted = not cached or (refresh and state != "pending")
    if wanted and await repo.enqueue_source_text(target):
        key = request.state.api_key
        await record_audit(
            actor=f"api-key:{key['label']}",
            action="article.source_text_request",
            entity="article",
            entity_id=target,
            payload={"key_prefix": key["key_prefix"], "refresh": refresh},
        )
    if not defer:
        await queue.process_due(limit=1, article_id=target)
    row = await repo.get_article(target)
    if not row:
        raise NotFound("Article not found.")
    response.headers["Cache-Control"] = "no-store"
    if row["source_text_status"] == "pending":
        response.status_code = 202
        due = row["source_text_next_at"]
        wait = int((due - datetime.now(UTC)).total_seconds()) if isinstance(due, datetime) else 30
        response.headers["Retry-After"] = str(max(wait, 5))
    return {"data": article_dto(row, detail=True)}
