from __future__ import annotations

import httpx
import pytest

from news_api.articles.http import partner as partner_http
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

    monkeypatch.setattr(partner_http, "fetch_page_text", fake)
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
async def test_transient_failures_are_retried_not_cached(client, writer, monkeypatch) -> None:
    calls = 0

    async def flaky(url: str, **_kwargs) -> PageResult:
        nonlocal calls
        calls += 1
        return PageResult("failed", error="http 500")

    monkeypatch.setattr(partner_http, "fetch_page_text", flaky)
    article = await add_article()
    url = f"{BASE}/{article['id']}/source-text"
    first = (await client.post(url, headers=headers(writer))).json()["data"]
    assert first["source_text_status"] == "failed"
    assert first["source_text"] is None
    assert first["source_text_error"] == "http 500"
    await client.post(url, headers=headers(writer))
    assert calls == 2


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
async def test_source_text_never_reaches_public_routes(client, writer, fetched) -> None:
    article = await add_article()
    await client.post(f"{BASE}/{article['id']}/source-text", headers=headers(writer))
    public = await client.get(
        f"/v1/news/{article['id']}", params={"industry": "legal", "locale": "en"}
    )
    assert public.status_code == 200
    assert "Fetched article body" not in public.text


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
    assert result.status == "failed"
    assert "/amp/story" not in seen
