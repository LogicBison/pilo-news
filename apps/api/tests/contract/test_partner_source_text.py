from __future__ import annotations

from datetime import UTC, datetime
from email.utils import format_datetime

import httpx
import pytest

from news_api.articles.application import source_text as queue
from news_api.articles.infrastructure import page_fetcher
from news_api.articles.infrastructure.page_fetcher import PageResult
from news_api.platform.db import fetch_one
from tests.contract.test_partner_articles import BASE, headers, make_key
from tests.helpers import add_article

PAGE = (
    "<html><body><article><h1>Title</h1><p>"
    + " ".join(["A full paragraph of real article text."] * 10)
    + "</p></article></body></html>"
)


@pytest.fixture
async def writer() -> str:
    return await make_key(["articles:read", "articles:write"])


@pytest.fixture
def fetched(monkeypatch):
    calls: list[str] = []

    async def fake(url: str, **_kwargs) -> PageResult:
        calls.append(url)
        return PageResult("ok", text="Fetched article body for processing.")

    monkeypatch.setattr(queue, "fetch_page_text", fake)
    return calls


@pytest.mark.asyncio
async def test_fetch_requires_a_write_key(client, fetched) -> None:
    article = await add_article()
    url = f"{BASE}/{article['id']}/source-text"
    assert (await client.post(url)).status_code == 401
    reader = await make_key(["articles:read"])
    assert (await client.post(url, headers=headers(reader))).status_code == 403
    assert fetched == []


@pytest.mark.asyncio
async def test_fetch_stores_text_and_serves_it_with_an_expiry(client, writer, fetched) -> None:
    article = await add_article()
    url = f"{BASE}/{article['id']}/source-text"
    reply = await client.post(url, headers=headers(writer))
    assert reply.status_code == 200
    data = reply.json()["data"]
    assert data["source_text"] == "Fetched article body for processing."
    assert data["source_text_status"] == "ok"
    assert data["source_text_expires_at"] > data["source_text_fetched_at"]
    # temporary text is not partner output: processing state is unchanged
    assert data["processing"] == "new"
    assert data["content"] is None
    read_back = (await client.get(f"{BASE}/{article['id']}", headers=headers(writer))).json()
    assert read_back["data"]["source_text"] == data["source_text"]
    assert "source_text" not in (await client.get(BASE, headers=headers(writer))).json()["data"][0]


@pytest.mark.asyncio
async def test_a_fresh_result_is_cached_until_refresh(client, writer, fetched) -> None:
    article = await add_article()
    url = f"{BASE}/{article['id']}/source-text"
    await client.post(url, headers=headers(writer))
    await client.post(url, headers=headers(writer))
    assert len(fetched) == 1
    await client.post(f"{url}?refresh=true", headers=headers(writer))
    assert len(fetched) == 2
    assert (await client.post(f"{url}?bogus=1", headers=headers(writer))).status_code == 400


@pytest.mark.asyncio
async def test_transient_failures_are_retried_with_backoff_then_given_up(
    client, writer, monkeypatch
) -> None:
    calls = 0

    async def flaky(url: str, **_kwargs) -> PageResult:
        nonlocal calls
        calls += 1
        return PageResult("failed", error="http 500")

    monkeypatch.setattr(queue, "fetch_page_text", flaky)
    article = await add_article()
    url = f"{BASE}/{article['id']}/source-text"
    first = await client.post(url, headers=headers(writer))
    assert first.status_code == 202
    data = first.json()["data"]
    assert data["source_text_status"] == "pending"
    assert data["source_text_error"] == "http 500"
    assert data["source_text_attempts"] == 1
    assert int(first.headers["retry-after"]) >= 5
    # asking again while it waits does not hit the publisher again
    await client.post(url, headers=headers(writer))
    assert calls == 1
    # make it due, run the worker pass until the attempts are spent
    for _ in range(4):
        await fetch_one(
            "UPDATE articles SET source_text_next_at = now() WHERE id = CAST(:id AS uuid) "
            "AND source_text_status = 'pending' RETURNING id",
            {"id": article["id"]},
        )
        await queue.process_due()
    final = (await client.get(f"{BASE}/{article['id']}", headers=headers(writer))).json()["data"]
    assert final["source_text_status"] == "failed"
    assert final["source_text_error"] == "http 500"
    assert calls == 4
    # a give-up is final until asked for again on purpose
    assert (await client.post(url, headers=headers(writer))).status_code == 200
    assert calls == 4


@pytest.mark.asyncio
async def test_paced_host_queues_the_request_without_spending_attempts(
    client, writer, monkeypatch
) -> None:
    results = [
        PageResult(
            "deferred",
            error="host is being paced (rate_limited); next try in 40s",
            retry_after_s=40.0,
        ),
        PageResult("ok", text="Text once the host allowed it."),
    ]

    async def paced(url: str, **_kwargs) -> PageResult:
        return results.pop(0)

    monkeypatch.setattr(queue, "fetch_page_text", paced)
    article = await add_article()
    url = f"{BASE}/{article['id']}/source-text"
    reply = await client.post(url, headers=headers(writer))
    assert reply.status_code == 202
    data = reply.json()["data"]
    assert data["source_text_status"] == "pending" and data["source_text_attempts"] == 0
    assert data["source_text_next_attempt_at"]
    assert data["source_text"] is None
    # nothing is due yet, so a pass does nothing
    assert await queue.process_due() == {}
    await fetch_one(
        "UPDATE articles SET source_text_next_at = now() WHERE id = CAST(:id AS uuid) RETURNING id",
        {"id": article["id"]},
    )
    assert await queue.process_due() == {"ok": 1}
    done = (await client.get(f"{BASE}/{article['id']}", headers=headers(writer))).json()["data"]
    assert done["source_text_status"] == "ok"
    assert done["source_text"] == "Text once the host allowed it."
    assert done["source_text_attempts"] == 0 and done["source_text_next_attempt_at"] is None


@pytest.mark.asyncio
async def test_defer_only_queues_and_one_page_per_host_per_pass(client, writer, fetched) -> None:
    first, second = (
        await add_article(canonical_suffix="q1"),
        await add_article(canonical_suffix="q2"),
    )
    for item in (first, second):
        await fetch_one(
            "UPDATE articles SET canonical_url = 'https://same-host.example.net/' || id::text "
            "WHERE id = CAST(:id AS uuid) RETURNING id",
            {"id": item["id"]},
        )
        reply = await client.post(
            f"{BASE}/{item['id']}/source-text?defer=true", headers=headers(writer)
        )
        assert reply.status_code == 202
    assert fetched == []
    assert await queue.process_due() == {"ok": 1, "waiting": 1}
    assert len(fetched) == 1
    assert await queue.process_due() == {"ok": 1}


@pytest.mark.asyncio
async def test_list_filters_and_reports_source_text_state(client, writer, fetched) -> None:
    ready, untouched = (
        await add_article(canonical_suffix="r1"),
        await add_article(canonical_suffix="r2"),
    )
    await client.post(f"{BASE}/{ready['id']}/source-text", headers=headers(writer))

    def ids(reply) -> set[str]:
        return {item["id"] for item in reply.json()["data"]}

    ok = await client.get(f"{BASE}?source_text=ok", headers=headers(writer))
    assert ready["id"] in ids(ok) and untouched["id"] not in ids(ok)
    assert all(item["source_text_status"] == "ok" for item in ok.json()["data"])
    none = await client.get(f"{BASE}?source_text=none", headers=headers(writer))
    assert untouched["id"] in ids(none) and ready["id"] not in ids(none)
    bad = await client.get(f"{BASE}?source_text=bogus", headers=headers(writer))
    assert bad.status_code == 400


@pytest.mark.asyncio
async def test_proprietary_sources_are_never_fetched(client, writer, fetched) -> None:
    article = await add_article()
    await fetch_one(
        "INSERT INTO sources (industry_id, name, feed_url, language, licence_type) "
        "SELECT industry_id, 'Prop', 'https://example.org/prop.xml', 'en', 'proprietary' "
        "FROM articles WHERE id = CAST(:id AS uuid) RETURNING id",
        {"id": article["id"]},
    )
    await fetch_one(
        "UPDATE articles SET source_id = (SELECT id FROM sources WHERE name = 'Prop') "
        "WHERE id = CAST(:id AS uuid) RETURNING id",
        {"id": article["id"]},
    )
    data = (
        await client.post(f"{BASE}/{article['id']}/source-text", headers=headers(writer))
    ).json()["data"]
    assert data["source_text_status"] == "skipped"
    assert data["source_text"] is None
    assert fetched == []


@pytest.mark.asyncio
async def test_expired_text_is_hidden_then_purged(client, writer, fetched) -> None:
    from news_api.articles.infrastructure.partner_repo import purge_expired_source_text

    article = await add_article()
    url = f"{BASE}/{article['id']}/source-text"
    await client.post(url, headers=headers(writer))
    await fetch_one(
        "UPDATE articles SET source_text_expires_at = now() - interval '1 minute' "
        "WHERE id = CAST(:id AS uuid) RETURNING id",
        {"id": article["id"]},
    )
    data = (await client.get(f"{BASE}/{article['id']}", headers=headers(writer))).json()["data"]
    assert data["source_text"] is None
    assert data["source_text_status"] == "expired"
    assert await purge_expired_source_text() == 1
    row = await fetch_one(
        "SELECT source_text FROM articles WHERE id = CAST(:id AS uuid)", {"id": article["id"]}
    )
    assert row == {"source_text": None}
    assert await purge_expired_source_text() == 0
    # an expired result is fetched again on request
    await client.post(url, headers=headers(writer))
    assert len(fetched) == 2


@pytest.mark.asyncio
async def test_partner_summary_and_link_are_public_with_source_text_private(
    client, writer, fetched
) -> None:
    article = await add_article(industry="logistics", language="es")
    path = f"{BASE}/{article['id']}"
    evidence = await client.post(f"{path}/source-text", headers=headers(writer))
    assert evidence.status_code == 200
    revision = evidence.json()["data"]["revision"]
    summary = "La autoridad publicó el calendario. Las inspecciones comienzan en enero."
    saved = await client.patch(
        path,
        headers=headers(writer),
        json={"summary": summary, "summary_language": "es", "expected_revision": revision},
    )
    assert saved.status_code == 200 and saved.json()["data"]["summary_source"] == "partner"
    public = await client.get(
        f"/v1/news/{article['id']}", params={"industry": "logistics", "locale": "es"}
    )
    assert public.status_code == 200
    assert public.json()["data"]["summary"] == summary
    assert "Fetched article body" not in public.text
    click = await client.get(f"/v1/outbound/{article['id']}", follow_redirects=False)
    assert click.status_code == 302 and click.headers["location"] == article["canonical_url"]


@pytest.mark.asyncio
async def test_unknown_article_is_404(client, writer, fetched) -> None:
    missing = "00000000-0000-4000-8000-000000000000"
    assert (
        await client.post(f"{BASE}/{missing}/source-text", headers=headers(writer))
    ).status_code == 404
    assert (
        await client.post(f"{BASE}/nope/source-text", headers=headers(writer))
    ).status_code == 404


# -- the page fetcher itself, against a mock publisher ------------------------------------


@pytest.fixture
def open_network(monkeypatch):
    class Settings:
        ssrf_allow_private = True

    monkeypatch.setattr(page_fetcher, "get_settings", lambda: Settings())


def mock_client(routes: dict[str, httpx.Response]) -> httpx.AsyncClient:
    def handler(request: httpx.Request) -> httpx.Response:
        return routes.get(request.url.path, httpx.Response(404))

    return httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)


@pytest.mark.asyncio
async def test_page_fetch_extracts_text(client, open_network) -> None:
    http = mock_client(
        {
            "/robots.txt": httpx.Response(200, text="User-agent: *\nAllow: /\n"),
            "/story": httpx.Response(200, text=PAGE, headers={"content-type": "text/html"}),
        }
    )
    result = await page_fetcher.fetch_page_text("https://ok-pub.example.net/story", client=http)
    assert result.status == "ok"
    assert "A full paragraph of real article text." in result.text


@pytest.mark.asyncio
async def test_page_fetch_obeys_robots_without_requesting_the_page(client, open_network) -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.path)
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /story\n")
        return httpx.Response(200, text=PAGE, headers={"content-type": "text/html"})

    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    result = await page_fetcher.fetch_page_text("https://robots-pub.example.net/story", client=http)
    assert result.status == "blocked"
    assert "robots" in (result.error or "")
    assert "/story" not in seen


@pytest.mark.asyncio
async def test_page_fetch_classifies_refusals_and_stubs(client, open_network) -> None:
    cases = {
        "denied-pub.example.net": (httpx.Response(403, text="no"), "blocked"),
        "gone-pub.example.net": (httpx.Response(404, text="gone"), "failed"),
        "stub-pub.example.net": (
            httpx.Response(200, text="<p>Enable JS</p>", headers={"content-type": "text/html"}),
            "failed",
        ),
        "pdf-pub.example.net": (
            httpx.Response(200, content=b"%PDF", headers={"content-type": "application/pdf"}),
            "failed",
        ),
    }
    for host, (reply, expected) in cases.items():
        http = mock_client({"/robots.txt": httpx.Response(404), "/story": reply})
        result = await page_fetcher.fetch_page_text(f"https://{host}/story", client=http)
        assert result.status == expected, host
        assert result.text == ""


@pytest.mark.asyncio
async def test_page_fetch_refuses_private_addresses(client) -> None:
    result = await page_fetcher.fetch_page_text("https://127.0.0.1/story")
    assert result.status == "blocked"


@pytest.mark.asyncio
async def test_page_fetch_falls_back_to_embedded_data_and_amp(client, open_network) -> None:
    sentence = "Server supplied sentence for the reader. "
    shell = (
        '<html><head><link rel="amphtml" href="/amp/story"></head>'
        '<body><div id="root"></div></body></html>'
    )
    ld = (
        '<html><body><div id="root"></div><script type="application/ld+json">'
        '{"@type":"NewsArticle","articleBody":"' + sentence * 10 + '"}</script></body></html>'
    )
    html = {"content-type": "text/html"}
    robots = httpx.Response(404)

    embedded = mock_client(
        {"/robots.txt": robots, "/s": httpx.Response(200, text=ld, headers=html)}
    )
    result = await page_fetcher.fetch_page_text("https://ld-pub.example.net/s", client=embedded)
    assert result.status == "ok" and "Server supplied sentence" in result.text

    amp = mock_client(
        {
            "/robots.txt": robots,
            "/story": httpx.Response(200, text=shell, headers=html),
            "/amp/story": httpx.Response(200, text=PAGE, headers=html),
        }
    )
    result = await page_fetcher.fetch_page_text("https://amp-pub.example.net/story", client=amp)
    assert result.status == "ok" and "A full paragraph" in result.text

    empty = mock_client(
        {"/robots.txt": robots, "/story": httpx.Response(200, text=shell, headers=html)}
    )
    result = await page_fetcher.fetch_page_text("https://none-pub.example.net/story", client=empty)
    assert result.status == "failed"


@pytest.mark.asyncio
async def test_amp_twin_still_obeys_robots(client, open_network) -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.path)
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /amp/\n")
        return httpx.Response(
            200,
            text='<head><link rel="amphtml" href="/amp/story"></head><body></body>',
            headers={"content-type": "text/html"},
        )

    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    result = await page_fetcher.fetch_page_text(
        "https://amprobots-pub.example.net/story", client=http
    )
    assert result.status == "blocked"
    assert result.error == "robots.txt disallows this page"
    assert "/amp/story" not in seen


@pytest.mark.asyncio
async def test_http_article_links_are_upgraded_to_https(client, open_network) -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(f"{request.url.scheme}://{request.url.path}")
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        return httpx.Response(200, text=PAGE, headers={"content-type": "text/html"})

    http = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    result = await page_fetcher.fetch_page_text("http://upgrade-pub.example.net/story", client=http)
    assert result.status == "ok"
    assert seen and all(item.startswith("https://") for item in seen)


@pytest.mark.asyncio
async def test_http_only_publisher_fails_with_a_plain_reason(client, open_network) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("no tls")

    http = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    result = await page_fetcher.fetch_page_text("http://plain-pub.example.net/story", client=http)
    assert result.status == "failed"
    assert "allow_http" not in (result.error or "")
    assert "plain http" in (result.error or "")


@pytest.mark.asyncio
async def test_one_refused_article_does_not_park_the_host(client, open_network) -> None:
    routes = {
        "/robots.txt": httpx.Response(200, text="User-agent: *\nAllow: /\n"),
        "/paywalled": httpx.Response(403, text="members only"),
        "/open": httpx.Response(200, text=PAGE, headers={"content-type": "text/html"}),
    }
    http = mock_client(routes)
    first = await page_fetcher.fetch_page_text(
        "https://mixed-pub.example.net/paywalled", client=http
    )
    assert first.status == "blocked"
    second = await page_fetcher.fetch_page_text("https://mixed-pub.example.net/open", client=http)
    assert second.status == "deferred"  # only the polite 5s gap between two pages
    # the host's feed bucket was never touched by the refused article
    assert (await page_fetcher.get_ledger().decide("mixed-pub.example.net")).allowed


@pytest.mark.asyncio
async def test_feed_text_is_kept_once_and_not_refetched(client, writer, fetched) -> None:
    from news_api.articles.infrastructure.repo import store_feed_text

    article = await add_article()
    body = "Full text carried by the feed entry. " * 20
    assert await store_feed_text(str(article["id"]), body, ttl_days=7) is True
    # identical text on the next poll must not renew the retention window
    assert await store_feed_text(str(article["id"]), body, ttl_days=7) is False
    url = f"{BASE}/{article['id']}/source-text"
    data = (await client.post(url, headers=headers(writer))).json()["data"]
    assert data["source_text"] == body
    assert data["source_text_origin"] == "feed"
    assert fetched == []  # the publisher was never contacted


@pytest.mark.asyncio
async def test_confirmed_login_wall_is_terminal_and_amp_is_skipped(
    client, writer, open_network, monkeypatch
) -> None:
    from news_api.articles.infrastructure.repo import store_feed_text

    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.path)
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        login = '<form action="/login"><input type="password"></form>'
        wall = PAGE.replace("</article>", f"{login}</article>")
        alt = '<link rel="amphtml" href="/amp/story">'
        return httpx.Response(200, text=f"{alt}{wall}", headers={"content-type": "text/html"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:

        async def fetch(url: str, **kwargs) -> PageResult:
            return await page_fetcher.fetch_page_text(url, client=http, **kwargs)

        monkeypatch.setattr(queue, "fetch_page_text", fetch)
        article = await add_article(title="Login wall queue test")
        reply = await client.post(f"{BASE}/{article['id']}/source-text", headers=headers(writer))
    assert reply.status_code == 200
    data = reply.json()["data"]
    assert (data["source_text_status"], data["source_text_error"]) == (
        "failed",
        "publisher login wall",
    )
    assert data["source_text"] is None and "/amp/story" not in seen
    assert await queue.process_due() == {}
    assert not await store_feed_text(article["id"], "A newer preview.", ttl_days=7)


@pytest.mark.asyncio
@pytest.mark.parametrize("status, wait_hours", [(429, 7), (503, 30)])
async def test_publisher_retry_after_controls_page_queue_and_host_wait(
    client, writer, open_network, monkeypatch, status: int, wait_hours: int
) -> None:
    from news_api.articles.infrastructure.politeness import HostLedger
    from news_api.platform.cache import get_redis

    wait = wait_hours * 3600
    now = 1_800_000_000
    ledger = HostLedger(now=lambda: now, mode="enforce")
    monkeypatch.setattr(page_fetcher, "get_ledger", lambda: ledger)
    header = (
        str(wait)
        if status == 429
        else format_datetime(datetime.fromtimestamp(now + wait, UTC), usegmt=True)
    )
    article = await add_article(title=f"Publisher retry test {status}")
    host = f"publisher-retry-{status}.example.net"
    await fetch_one(
        "UPDATE articles SET canonical_url = :url WHERE id = CAST(:id AS uuid) RETURNING id",
        {"url": f"https://{host}/story", "id": article["id"]},
    )
    routes = {"/story": httpx.Response(status, headers={"Retry-After": header})}
    async with mock_client(routes) as http:

        async def fetch(url: str, **kwargs) -> PageResult:
            return await page_fetcher.fetch_page_text(url, client=http, **kwargs)

        monkeypatch.setattr(queue, "fetch_page_text", fetch)
        reply = await client.post(f"{BASE}/{article['id']}/source-text", headers=headers(writer))
    data = reply.json()["data"]
    assert (await ledger.decide(f"page:{host}")).wait_s == wait
    redis = await get_redis()
    assert await redis.ttl(f"fetch:host:page:{host}") >= wait - 1
    if wait_hours < 24:
        assert reply.status_code == 202 and data["source_text_attempts"] == 1
        assert int(reply.headers["retry-after"]) >= wait - 2
    else:
        assert reply.status_code == 200 and data["source_text_status"] == "failed"
        assert data["source_text_error"].startswith("http 503")
