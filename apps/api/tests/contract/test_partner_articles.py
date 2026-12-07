from __future__ import annotations

import pytest

from news_api.editorial.infrastructure.repo import create_api_key
from news_api.platform.db import fetch_all, fetch_one
from news_api.platform.security import generate_api_key
from tests.helpers import add_article

BASE = "/v1/partner/articles"


async def make_key(scopes: list[str], *, rate_limit: int = 600) -> str:
    plaintext, key_hash, prefix = generate_api_key()
    await create_api_key(
        label="partner-test",
        key_hash=key_hash,
        key_prefix=prefix,
        scopes=scopes,
        rate_limit=rate_limit,
    )
    return plaintext


def headers(key: str) -> dict[str, str]:
    return {"x-api-key": key}


@pytest.fixture
async def reader() -> str:
    return await make_key(["articles:read"])


@pytest.fixture
async def writer() -> str:
    return await make_key(["articles:read", "articles:write"])


@pytest.mark.asyncio
async def test_a_key_is_mandatory(client) -> None:
    assert (await client.get(BASE)).status_code == 401
    assert (await client.patch(f"{BASE}/x", json={"title": "t"})).status_code == 401
    bad = await client.get(BASE, headers={"x-api-key": "sn_live_nope"})
    assert bad.status_code == 401
    assert bad.json()["type"].endswith("/invalid-key")


@pytest.mark.asyncio
async def test_scopes_are_enforced(client, reader) -> None:
    article = await add_article()
    public_only = await make_key(["read"])
    denied = await client.get(BASE, headers=headers(public_only))
    assert denied.status_code == 403
    assert (await client.get(BASE, headers=headers(reader))).status_code == 200
    write = await client.patch(
        f"{BASE}/{article['id']}", json={"title": "New"}, headers=headers(reader)
    )
    assert write.status_code == 403
    # a partner key must not unlock the public routes either
    public = await client.get("/v1/news", headers=headers(reader), params={"industry": "legal"})
    assert public.status_code == 403


@pytest.mark.asyncio
async def test_list_filters_and_processing_state(client, reader) -> None:
    fresh = await add_article(title="Fresh article awaiting work")
    summarized = await add_article(title="Summarized only article", summary="A short summary.")
    hidden = await add_article(title="Hidden article here", status="hidden")
    spanish = await add_article(title="Un articulo en espanol", language="es")

    everything = (await client.get(BASE, headers=headers(reader))).json()
    assert everything["meta"]["count"] == 4
    by_id = {row["id"]: row for row in everything["data"]}
    assert by_id[str(fresh["id"])]["processing"] == "new"
    assert by_id[str(summarized["id"])]["processing"] == "summarized"
    assert "content" not in by_id[str(fresh["id"])]

    def ids(payload: dict) -> set[str]:
        return {row["id"] for row in payload["data"]}

    async def get(**params: str) -> dict:
        response = await client.get(BASE, headers=headers(reader), params=params)
        assert response.status_code == 200, response.text
        return response.json()

    assert ids(await get(processing="summarized")) == {str(summarized["id"])}
    assert ids(await get(status="hidden")) == {str(hidden["id"])}
    assert ids(await get(language="es")) == {str(spanish["id"])}
    assert str(hidden["id"]) not in ids(await get(status="published"))
    assert ids(await get(industry="legal", q="Fresh")) == {str(fresh["id"])}
    assert (await get(industry="finance"))["meta"]["count"] == 0


@pytest.mark.asyncio
async def test_list_rejects_bad_queries(client, reader) -> None:
    for params in (
        {"status": "nope"},
        {"processing": "nope"},
        {"limit": "0"},
        {"limit": "101"},
        {"updated_since": "yesterday"},
        {"bogus": "1"},
        {"cursor": "not-a-cursor"},
        {"source_id": "not-a-uuid"},
        {"q": "ab"},
    ):
        response = await client.get(BASE, headers=headers(reader), params=params)
        assert response.status_code == 400, params


@pytest.mark.asyncio
async def test_keyset_pagination_walks_every_article_once(client, reader) -> None:
    created = {
        str((await add_article(title=f"Paged article number {n}", canonical_suffix=str(n)))["id"])
        for n in range(5)
    }
    seen: list[str] = []
    cursor = None
    for _ in range(10):
        params = {"limit": "2", **({"cursor": cursor} if cursor else {})}
        body = (await client.get(BASE, headers=headers(reader), params=params)).json()
        seen += [row["id"] for row in body["data"]]
        cursor = body["meta"]["next_cursor"]
        if not cursor:
            break
    assert len(seen) == len(set(seen)) == 5
    assert set(seen) == created


@pytest.mark.asyncio
async def test_updated_since_returns_only_later_changes(client, reader, writer) -> None:
    first = await add_article(title="Older article untouched")
    second = await add_article(title="Article that will change")
    stamp = (await client.get(f"{BASE}/{first['id']}", headers=headers(reader))).json()["data"][
        "updated_at"
    ]
    await client.patch(
        f"{BASE}/{second['id']}", json={"summary": "Changed."}, headers=headers(writer)
    )
    body = (await client.get(BASE, headers=headers(reader), params={"updated_since": stamp})).json()
    assert {row["id"] for row in body["data"]} == {str(second["id"])}


@pytest.mark.asyncio
async def test_counts_by_processing(client, reader, writer) -> None:
    done = await add_article(title="Article that becomes ready")
    await add_article(title="Article left as new")
    await client.patch(
        f"{BASE}/{done['id']}",
        json={"content": "Full body.", "summary": "Brief."},
        headers=headers(writer),
    )
    counts = (await client.get(f"{BASE}/counts", headers=headers(reader))).json()["data"]
    assert counts == {
        "new": 1,
        "parsed": 0,
        "summarized": 0,
        "ready": 1,
        "partial": 0,
        "total": 2,
    }


@pytest.mark.asyncio
async def test_write_back_moves_the_article_to_ready(client, reader, writer) -> None:
    article = await add_article()
    url = f"{BASE}/{article['id']}"

    parsed = await client.patch(
        url, json={"content": "  The full article body.  "}, headers=headers(writer)
    )
    assert parsed.status_code == 200
    data = parsed.json()["data"]
    assert data["processing"] == "parsed"
    assert data["content"] == "The full article body."
    assert data["revision"] == 2
    assert parsed.headers["etag"] == '"2"'

    ready = await client.patch(
        url,
        json={"title": "Better title", "summary": "A partner summary."},
        headers=headers(writer),
    )
    data = ready.json()["data"]
    assert data["processing"] == "ready"
    assert data["title"] == "Better title"
    assert data["summary_source"] == "partner"
    assert data["summary_language"] == article["language"]
    assert data["revision"] == 3

    read_back = (await client.get(url, headers=headers(reader))).json()["data"]
    assert read_back["content"] == "The full article body."


@pytest.mark.asyncio
async def test_write_validation(client, writer) -> None:
    article = await add_article()
    url = f"{BASE}/{article['id']}"
    for body in (
        {},
        {"title": "   "},
        {"content": "bad\u0000byte"},
        {"summary": "x" * 4001},
        {"unknown": "field"},
        {"summary_language": "es"},
        {"summary": "ok", "summary_language": "fr"},
        {"title": "ok", "expected_revision": 0},
    ):
        response = await client.patch(url, json=body, headers=headers(writer))
        assert response.status_code == 422, body
    assert (
        await client.patch(f"{BASE}/not-a-uuid", json={"title": "t"}, headers=headers(writer))
    ).status_code == 404
    missing = "00000000-0000-4000-8000-000000000000"
    assert (
        await client.patch(f"{BASE}/{missing}", json={"title": "t"}, headers=headers(writer))
    ).status_code == 404


@pytest.mark.asyncio
async def test_stale_revision_is_refused(client, writer) -> None:
    article = await add_article()
    url = f"{BASE}/{article['id']}"
    ok = await client.patch(
        url, json={"title": "First", "expected_revision": 1}, headers=headers(writer)
    )
    assert ok.status_code == 200
    stale = await client.patch(
        url, json={"title": "Second", "expected_revision": 1}, headers=headers(writer)
    )
    assert stale.status_code == 409
    assert stale.json()["type"].endswith("/conflict")


@pytest.mark.asyncio
async def test_write_is_audited_with_the_key_not_the_secret(client, writer) -> None:
    article = await add_article()
    await client.patch(
        f"{BASE}/{article['id']}", json={"content": "Body."}, headers=headers(writer)
    )
    rows = await fetch_all("SELECT actor, action, payload FROM audit_events")
    row = next(r for r in rows if r["action"] == "article.partner_write")
    assert row["actor"] == "api-key:partner-test"
    assert row["payload"]["fields"] == ["content"]
    assert writer not in str(row["payload"])


@pytest.mark.asyncio
async def test_partner_content_stays_off_public_routes(client, writer) -> None:
    article = await add_article()
    await client.patch(
        f"{BASE}/{article['id']}",
        json={"content": "PRIVATE-BODY-MARKER", "summary": "Public summary."},
        headers=headers(writer),
    )
    public = await client.get(
        f"/v1/news/{article['id']}", params={"industry": "legal", "locale": "en"}
    )
    assert public.status_code == 200
    assert "PRIVATE-BODY-MARKER" not in public.text


@pytest.mark.asyncio
async def test_reingest_keeps_partner_title_and_summary(client, writer) -> None:
    from news_api.articles.domain.models import Candidate
    from news_api.articles.infrastructure.repo import upsert_article

    article = await add_article()
    await client.patch(
        f"{BASE}/{article['id']}",
        json={"title": "Partner title", "content": "Body."},
        headers=headers(writer),
    )
    row = await fetch_one(
        "SELECT * FROM articles WHERE id = CAST(:id AS uuid)", {"id": article["id"]}
    )
    assert row
    candidate = Candidate(
        industry_id=str(row["industry_id"]),
        source_id=None,
        source_name="Test Source",
        source_trust=0.9,
        title="Feed title changed upstream",
        url=row["canonical_url"],
        canonical_url=row["canonical_url"],
        excerpt="new excerpt",
        publisher="Test Publisher",
        language=row["language"],
        published_at=row["published_at"],
        article_id=str(row["id"]),
        score=1.0,
    )
    await upsert_article(candidate)
    after = await fetch_one(
        "SELECT title, title_og, content, excerpt, excerpt_og FROM articles WHERE id = CAST(:id AS uuid)",
        {"id": article["id"]},
    )
    assert after["title"] == "Partner title"
    assert after["title_og"] == "A regulation update for professional readers"
    assert after["content"] == "Body."
    assert after["excerpt"] == "Regulators published a compliance update that changes deadlines."
    assert after["excerpt_og"] == "Regulators published a compliance update that changes deadlines."


@pytest.mark.asyncio
async def test_a_title_without_full_text_is_partial_and_keeps_the_excerpt(
    client, reader, writer
) -> None:
    from news_api.platform.db import execute

    article = await add_article(
        title="Feed headline", excerpt="The publisher blurb stays in the record."
    )
    await execute(
        """
        UPDATE articles
        SET source_text_status = 'failed', source_text_error = 'publisher paywall'
        WHERE id = CAST(:id AS uuid)
        """,
        {"id": article["id"]},
    )
    written = await client.patch(
        f"{BASE}/{article['id']}",
        json={"title": "Title only"},
        headers=headers(writer),
    )
    assert written.status_code == 200
    data = written.json()["data"]
    assert data["coverage"] == "partial"
    assert data["processing"] == "partial"
    assert data["title"] == "Title only"
    assert data["title_og"] == "Feed headline"
    assert data["summary"] is None
    assert data["excerpt"] == "The publisher blurb stays in the record."
    assert data["excerpt_og"] == "The publisher blurb stays in the record."
    listed = await client.get(BASE, headers=headers(reader), params={"processing": "new"})
    assert str(article["id"]) not in {row["id"] for row in listed.json()["data"]}
    public = await client.get("/v1/news", params={"industry": "legal", "locale": "en"})
    card = next(row for row in public.json()["data"] if row["id"] == str(article["id"]))
    assert card["coverage"] == "partial"
    assert card["summary"] is None
    assert card["excerpt"] == "The publisher blurb stays in the record."
    assert card["title"] == "Title only"
    assert card["title_og"] == "Feed headline"

    saved = await client.patch(
        f"{BASE}/{article['id']}",
        json={"summary": "A written summary of the story."},
        headers=headers(writer),
    )
    assert saved.json()["data"]["coverage"] == "saved"
    assert saved.json()["data"]["processing"] == "summarized"


@pytest.mark.asyncio
async def test_a_title_with_an_empty_summary_is_partial_even_when_text_exists(
    client, writer
) -> None:
    from news_api.platform.db import execute

    article = await add_article(title="Feed headline")
    await execute(
        """
        UPDATE articles
        SET source_text = 'Full page text that is long enough to summarize from.',
            source_text_status = 'ok',
            source_text_expires_at = now() + interval '2 days'
        WHERE id = CAST(:id AS uuid)
        """,
        {"id": article["id"]},
    )
    written = await client.patch(
        f"{BASE}/{article['id']}",
        json={"title": "Corrected title"},
        headers=headers(writer),
    )
    assert written.status_code == 200
    assert written.json()["data"]["coverage"] == "partial"
    assert written.json()["data"]["title"] == "Corrected title"
    assert written.json()["data"]["excerpt_og"] == written.json()["data"]["excerpt"]


@pytest.mark.asyncio
async def test_rate_limit_applies_per_key(client) -> None:
    key = await make_key(["articles:read"], rate_limit=2)
    codes = [(await client.get(BASE, headers=headers(key))).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


@pytest.mark.asyncio
async def test_admin_can_issue_a_scoped_key(admin_client) -> None:
    created = await admin_client.post(
        "/v1/admin/api-keys",
        json={"label": "partner", "scopes": ["articles:read", "articles:write"]},
    )
    assert created.status_code == 201
    assert created.json()["data"]["scopes"] == ["articles:read", "articles:write"]
    default = await admin_client.post("/v1/admin/api-keys", json={"label": "public"})
    assert default.json()["data"]["scopes"] == ["read"]
    bad = await admin_client.post("/v1/admin/api-keys", json={"label": "x", "scopes": ["admin"]})
    assert bad.status_code == 422
