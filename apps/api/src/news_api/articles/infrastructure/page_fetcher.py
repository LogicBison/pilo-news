"""Fetch one article page for temporary processing, politely.

Same rules as the feed fetcher: robots.txt first, then the per-host pacing
ledger, every hop pinned to an address that was checked as public. The text is
for the partner processing worker only; nothing here republishes it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

import httpx
import structlog

from news_api.articles.infrastructure.fetcher import (
    MAX_REDIRECTS,
    TIMEOUT,
    _pin_to_address,
    _read_capped,
    get_ledger,
    validate_fetch_url,
)
from news_api.articles.infrastructure.politeness import USER_AGENT, is_challenge, robots_allowed
from news_api.articles.infrastructure.text_extract import extract_text
from news_api.platform.settings import get_settings

log = structlog.get_logger(__name__)

HTML_TYPES = ("text/html", "application/xhtml+xml")


@dataclass(frozen=True)
class PageResult:
    status: str  # ok | blocked | failed
    text: str = ""
    error: str | None = None


def _decode(body: bytes, content_type: str | None) -> str:
    charset = None
    if content_type:
        match = re.search(r"charset=([\w-]+)", content_type, re.IGNORECASE)
        charset = match.group(1) if match else None
    if not charset:
        meta = re.search(rb"<meta[^>]+charset=[\"']?([\w-]+)", body[:4096], re.IGNORECASE)
        charset = meta.group(1).decode("ascii", "ignore") if meta else "utf-8"
    try:
        return body.decode(charset, errors="replace")
    except LookupError:
        return body.decode("utf-8", errors="replace")


async def fetch_page_text(
    url: str,
    *,
    allow_http: bool = False,
    client: httpx.AsyncClient | None = None,
) -> PageResult:
    settings = get_settings()
    permit_private = settings.ssrf_allow_private
    ledger = get_ledger()
    http = client or httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=False)
    headers = {"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml;q=0.9"}
    redirects = 0
    try:
        while True:
            host = urlsplit(url).hostname or ""
            try:
                allowed, crawl_delay = await robots_allowed(
                    url,
                    client=http,
                    validator=lambda candidate: validate_fetch_url(
                        candidate, allow_http=allow_http, allow_private=permit_private
                    ),
                )
            except ValueError as exc:
                return PageResult("blocked", error=str(exc))
            if not allowed:
                return PageResult("blocked", error="robots.txt disallows this page")
            decision = await ledger.decide(host, crawl_delay=crawl_delay)
            if not decision.allowed:
                return PageResult(
                    "failed",
                    error=f"rate limited ({decision.reason}); retry in {int(decision.wait_s)}s",
                )
            try:
                request_url, host_headers, extensions = await _pin_to_address(
                    url, allow_http=allow_http, allow_private=permit_private
                )
            except ValueError as exc:
                return PageResult("blocked", error=str(exc))
            async with http.stream(
                "GET", request_url, headers={**headers, **host_headers}, extensions=extensions
            ) as response:
                status = response.status_code
                if status in (301, 302, 303, 307, 308):
                    location = response.headers.get("location")
                    if not location or redirects >= MAX_REDIRECTS:
                        return PageResult("failed", error="bad or too many redirects")
                    redirects += 1
                    url = urljoin(url, location)
                    continue
                if status in (401, 403):
                    body = await _read_capped(response)
                    await ledger.record(host, "challenge" if is_challenge(body) else "denied")
                    return PageResult("blocked", error=f"publisher refused access (http {status})")
                if status in (429, 503):
                    await ledger.record(host, "rate_limited")
                    return PageResult(
                        "failed", error=f"http {status}: publisher asked us to slow down"
                    )
                if status >= 400:
                    await ledger.record(host, "http_4xx" if status < 500 else "http_5xx")
                    return PageResult("failed", error=f"http {status}")
                body = await _read_capped(response)
                declared = response.headers.get("content-type") or ""
                if is_challenge(body):
                    await ledger.record(host, "challenge")
                    return PageResult("blocked", error="anti-bot challenge page")
                if declared and not declared.lower().startswith(HTML_TYPES):
                    await ledger.record(host, "ok")
                    return PageResult(
                        "failed", error=f"not an HTML page ({declared.split(';')[0]})"
                    )
                await ledger.record(host, "ok")
                text = extract_text(_decode(body, declared))
                if not text:
                    return PageResult(
                        "failed", error="no article text found (paywall or script-rendered page)"
                    )
                return PageResult("ok", text=text)
    except (httpx.HTTPError, ValueError) as exc:
        log.info("page_fetch.error", host=urlsplit(url).hostname, error=type(exc).__name__)
        return PageResult("failed", error=f"fetch failed: {type(exc).__name__}")
    finally:
        if client is None:
            await http.aclose()
