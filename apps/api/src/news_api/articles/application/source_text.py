"""The source-text queue: this app's worker fetches a page only for a row it queued.

A partner cannot enqueue a row. A request is a row in state 'pending', queued by
this app (the operator retry command, or a row already waiting). This module takes
due rows, downloads each page through the polite fetcher and records one of:

* a final result (text, a refusal, a licence skip, or a give-up with its reason);
* "try again later" — a publisher response spends an attempt, local pacing does not;
* a failed attempt, retried with backoff up to ``MAX_ATTEMPTS``.

Nothing here uses AI. At most one page per host is downloaded in a pass.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from urllib.parse import urlsplit

import structlog

from news_api.articles.infrastructure import partner_repo as repo
from news_api.articles.infrastructure.page_fetcher import (
    NO_ARTICLE_TEXT,
    PageResult,
    fetch_page_text,
)
from news_api.articles.infrastructure.text_extract import LOGIN_WALL, PAYWALL
from news_api.platform.clock import utcnow
from news_api.platform.db import fetch_all
from news_api.platform.settings import get_settings

log = structlog.get_logger(__name__)

MIN_DEFER_S = 30.0
BACKOFF_BASE_S = 300.0
BACKOFF_CAP_S = 3600.0


def _backoff(attempts: int) -> float:
    return min(BACKOFF_BASE_S * (2 ** max(attempts - 1, 0)), BACKOFF_CAP_S)


async def _final(article_id: str, result: PageResult) -> None:
    await repo.store_source_text(
        article_id,
        status=result.status,
        text_value=result.text or None,
        error=result.error,
        ttl_days=get_settings().source_text_ttl_days,
    )


async def _handle(row: dict[str, Any]) -> str:
    article_id = str(row["id"])
    requested = row["requested_at"]
    now = utcnow()
    max_age = timedelta(hours=repo.QUEUE_MAX_AGE_HOURS)
    remaining_s = (
        (requested + max_age - now) if isinstance(requested, datetime) else max_age
    ).total_seconds()
    if remaining_s <= 0:
        await _final(article_id, PageResult("failed", error="gave up: the host stayed unavailable"))
        return "failed"
    if row["licence_type"] == "proprietary":
        await _final(
            article_id, PageResult("skipped", error="proprietary source: headline and link only")
        )
        return "skipped"
    result = await fetch_page_text(row["canonical_url"], allow_http=bool(row["allow_http"]))
    if result.status in ("ok", "blocked") or result.error in (LOGIN_WALL, PAYWALL):
        await _final(article_id, result)
        return result.status
    if result.status == "deferred":
        delay = max(result.retry_after_s, MIN_DEFER_S)
        # A 429/503 is the publisher answering us, so it spends a try; being paced
        # by our own ledger is not an attempt at all.
        asked_to_slow = result.publisher_retry
        attempts = int(row["attempts"]) + (1 if asked_to_slow else 0)
        if delay >= remaining_s or (asked_to_slow and attempts >= repo.MAX_ATTEMPTS):
            await _final(article_id, PageResult("failed", error=result.error))
            return "failed"
        await repo.reschedule_source_text(
            article_id, delay_s=delay, error=result.error, attempt=asked_to_slow
        )
        return "deferred"
    attempts = int(row["attempts"]) + 1
    if attempts >= repo.MAX_ATTEMPTS:
        await _final(article_id, result)
        return "failed"
    await repo.reschedule_source_text(
        article_id, delay_s=_backoff(attempts), error=result.error, attempt=True
    )
    return "retry"


async def requeue_unextracted_pages(*, days: int, apply: bool) -> dict[str, Any]:
    """Queue another page fetch for recent false empties.

    Only a stored ``no article text found`` is eligible. Login walls, paywalls,
    and other failures stay as they are. Nothing is downloaded here: the worker
    drains the queue, one page per host per pass. A second page on the same
    host waits out that host's cool-off.
    """
    if days < 1:
        raise ValueError("days must be at least 1")
    rows = await fetch_all(
        """
        SELECT id::text AS id, canonical_url
        FROM articles
        WHERE status = 'published'
          AND source_text_status = 'failed'
          AND source_text_error = :error
          AND published_at >= now() - make_interval(days => :days)
        ORDER BY canonical_url
        """,
        {"error": NO_ARTICLE_TEXT, "days": days},
    )
    hosts: dict[str, int] = {}
    queued = 0
    floor = max(float(get_settings().fetch_host_floor_s), 5.0)
    for row in rows:
        host = urlsplit(str(row["canonical_url"])).hostname or ""
        index = hosts.get(host, 0)
        hosts[host] = index + 1
        if not apply:
            continue
        if not await repo.enqueue_source_text(str(row["id"])):
            continue
        queued += 1
        if index:
            await repo.reschedule_source_text(
                str(row["id"]), delay_s=index * floor, error=None, attempt=False
            )
    return {
        "matched": len(rows),
        "queued": queued,
        "apply": apply,
        "days": days,
        "hosts": dict(sorted(hosts.items())),
    }


async def process_due(*, limit: int = 20, article_id: str | None = None) -> dict[str, int]:
    """One pass over the queue. Returns how many requests ended in each way."""
    claimed = await repo.claim_source_text(limit=limit, article_id=article_id)
    done: dict[str, int] = {}
    hosts: set[str] = set()
    for row in claimed:
        host = urlsplit(str(row["canonical_url"])).hostname or ""
        if host in hosts:
            # One page per host per pass: hand the lease back, the next pass takes it.
            await repo.reschedule_source_text(
                str(row["id"]), delay_s=0.0, error=None, attempt=False
            )
            done["waiting"] = done.get("waiting", 0) + 1
            continue
        hosts.add(host)
        try:
            outcome = await _handle(row)
        except Exception as exc:  # one bad row must not stall the queue
            log.warning("source_text.error", article=str(row["id"]), error=type(exc).__name__)
            await repo.reschedule_source_text(
                str(row["id"]), delay_s=BACKOFF_BASE_S, error="internal error", attempt=True
            )
            outcome = "error"
        done[outcome] = done.get(outcome, 0) + 1
    return done
