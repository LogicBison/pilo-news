"""Fetch one article page for temporary processing, politely.

Same rules as the feed fetcher: robots.txt first, then the per-host pacing
ledger, every hop pinned to an address that was checked as public. The text is
for the partner processing worker only; nothing here republishes it.
"""

from __future__ import annotations

import asyncio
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
    parse_retry_after,
    validate_fetch_url,
)
from news_api.articles.infrastructure.politeness import USER_AGENT, is_challenge, robots_allowed
from news_api.articles.infrastructure.text_extract import find_amp_url, resolve_html
from news_api.platform.settings import get_settings

log = structlog.get_logger(__name__)

HTML_TYPES = ("text/html", "application/xhtml+xml")
AMP_MAX_WAIT_S = 10.0
NO_ARTICLE_TEXT = "no article text found"


@dataclass(frozen=True)
class PageResult:
    # ok | blocked (refused for good) | failed (could not read it) | deferred (try later)
    status: str
    text: str = ""
    error: str | None = None
    retry_after_s: float = 0.0
    publisher_retry: bool = False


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


def _page_problem(exc: ValueError) -> str:
    """Feed-validation wording does not fit an article page; say what actually happened."""
    message = str(exc)
    if "allow_http" in message:
        return "this page is only offered over plain http, which this source does not allow"
    return message.replace("feed_url", "page url").replace("feed host", "page host")


async def _fetch_html(
    http: httpx.AsyncClient, url: str, *, allow_http: bool, wait_up_to: float = 0.0
) -> tuple[PageResult | None, str, str]:
    """One polite page download: ``(refusal, html, final_url)``; refusal is None on success."""
    permit_private = get_settings().ssrf_allow_private
    ledger = get_ledger()
    headers = {"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml;q=0.9"}
    redirects = 0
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
            return PageResult("blocked", error=_page_problem(exc)), "", url
        if not allowed:
            return PageResult("blocked", error="robots.txt disallows this page"), "", url
        # Page downloads keep their own pacing row: a publisher refusing article pages
        # must not park the feed poll for the same host, nor the other way round.
        bucket = f"page:{host}"
        decision = await ledger.decide(bucket, crawl_delay=crawl_delay)
        if not decision.allowed and decision.note == "floor" and decision.wait_s <= wait_up_to:
            # The polite gap between two requests to one host is shorter than we are
            # willing to wait here: honour it, then ask again.
            await asyncio.sleep(decision.wait_s + 0.05)
            decision = await ledger.decide(bucket, crawl_delay=crawl_delay)
        if not decision.allowed:
            wait = int(decision.wait_s)
            error = f"host is being paced ({decision.reason}); next try in {wait}s"
            return PageResult("deferred", error=error, retry_after_s=decision.wait_s), "", url
        try:
            request_url, host_headers, extensions = await _pin_to_address(
                url, allow_http=allow_http, allow_private=permit_private
            )
        except ValueError as exc:
            return PageResult("blocked", error=_page_problem(exc)), "", url
        async with http.stream(
            "GET", request_url, headers={**headers, **host_headers}, extensions=extensions
        ) as response:
            status = response.status_code
            if status in (301, 302, 303, 307, 308):
                location = response.headers.get("location")
                if not location or redirects >= MAX_REDIRECTS:
                    return PageResult("failed", error="bad or too many redirects"), "", url
                redirects += 1
                url = urljoin(url, location)
                continue
            if status in (401, 403):
                body = await _read_capped(response)
                # One refused article (often a paywall) says nothing about the others:
                # only an anti-bot challenge earns a host-wide pause.
                await ledger.record(bucket, "challenge" if is_challenge(body) else "http_4xx")
                refusal = PageResult("blocked", error=f"publisher refused access (http {status})")
                return refusal, "", url
            if status in (429, 503):
                retry_after = parse_retry_after(
                    response.headers.get("retry-after"), now=ledger.now()
                )
                await ledger.record(bucket, "rate_limited", retry_after=retry_after)
                error = f"http {status}: publisher asked us to slow down"
                delay = retry_after if retry_after is not None else 300.0
                return (
                    PageResult("deferred", error=error, retry_after_s=delay, publisher_retry=True),
                    "",
                    url,
                )
            if status >= 400:
                await ledger.record(bucket, "http_4xx" if status < 500 else "http_5xx")
                return PageResult("failed", error=f"http {status}"), "", url
            body = await _read_capped(response)
            declared = response.headers.get("content-type") or ""
            if is_challenge(body):
                await ledger.record(bucket, "challenge")
                return PageResult("blocked", error="anti-bot challenge page"), "", url
            await ledger.record(bucket, "ok")
            if declared and not declared.lower().startswith(HTML_TYPES):
                kind = declared.split(";")[0]
                return PageResult("failed", error=f"not an HTML page ({kind})"), "", url
            return None, _decode(body, declared), url


async def fetch_page_text(
    url: str,
    *,
    allow_http: bool = False,
    client: httpx.AsyncClient | None = None,
) -> PageResult:
    """Page text by rule, in order: the HTML itself, data embedded in it, its AMP twin.

    Scripts are never executed. Paywalls, logins and anti-bot challenges stay
    refusals; none of the fallbacks tries to get around them. A feed that links
    ``http://`` pages is upgraded to https first; plain http is used only when the
    source allows it and the secure address cannot be reached.
    """
    http = client or httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=False)
    try:
        parts = urlsplit(url)
        if parts.scheme == "http":
            secure = parts._replace(
                scheme="https", netloc=parts.netloc.removesuffix(":80")
            ).geturl()
            try:
                return await _fetch_page(http, secure, allow_http=allow_http)
            except (httpx.HTTPError, ValueError) as exc:
                log.info(
                    "page_fetch.https_upgrade_failed", host=parts.hostname, error=type(exc).__name__
                )
                if not allow_http:
                    return PageResult(
                        "failed",
                        error="publisher page is not reachable over https and this source "
                        "does not allow plain http",
                    )
        return await _fetch_page(http, url, allow_http=allow_http)
    except (httpx.HTTPError, ValueError) as exc:
        log.info("page_fetch.error", host=urlsplit(url).hostname, error=type(exc).__name__)
        return PageResult("failed", error=f"fetch failed: {type(exc).__name__}")
    finally:
        if client is None:
            await http.aclose()


async def _fetch_page(http: httpx.AsyncClient, url: str, *, allow_http: bool) -> PageResult:
    refusal, html, final_url = await _fetch_html(http, url, allow_http=allow_http)
    if refusal:
        return refusal
    text, access_wall = resolve_html(html)
    if access_wall:
        return PageResult("failed", error=access_wall)
    if text:
        return PageResult("ok", text=text)
    amp_url = find_amp_url(html, final_url)
    if amp_url and amp_url != final_url:
        refusal, amp_html, _ = await _fetch_html(
            http, amp_url, allow_http=allow_http, wait_up_to=AMP_MAX_WAIT_S
        )
        if refusal:
            return refusal
        text, access_wall = resolve_html(amp_html)
        if access_wall:
            return PageResult("failed", error=access_wall)
        if text:
            return PageResult("ok", text=text)
    return PageResult("failed", error=NO_ARTICLE_TEXT)
