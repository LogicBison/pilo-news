from __future__ import annotations

import pytest

from tests.helpers import add_article


@pytest.mark.asyncio
async def test_bundle_shape_and_layout(client) -> None:
    for index in range(8):
        await add_article(
            title=f"Bundle story {index}",
            canonical_suffix=f"-b{index}",
            score=10 - index,
        )
    response = await client.get("/v1/news/bundle?industry=legal&locale=en")
    assert response.status_code == 200
    body = response.json()
    data = body["data"]
    for key in (
        "generated_at",
        "language",
        "fallback",
        "total",
        "splash",
        "columns",
        "items",
        "topics",
        "sources",
        "featured",
        "ai_summary",
        "retention_max_age_days",
        "industry",
    ):
        assert key in data, key
    assert data["language"] == "en"
    assert body["meta"]["fallback"] is False
    assert len(data["splash"]) == 3
    assert len(data["columns"]) == 3
    assert data["items"][0]["id"] == data["featured"]["lead"]["id"]
    assert data["total"] == 8
    assert data["industry"]["slug"] == "legal"
    assert data["industry"]["theme"]["layout"] == "editorial"
    assert data["industry"]["cta"]["kind"] == "consultation"
    # R16: which asset a channel offers is channel config, not JSX.
    assert data["industry"]["cta"]["asset"] == "legal-regulatory-calendar"


@pytest.mark.asyncio
async def test_empty_bundle_stays_in_language(client) -> None:
    response = await client.get("/v1/news/bundle?industry=financial&locale=es")
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["language"] == "es"
    assert data["fallback"] is False
    assert data["items"] == []
    assert data["total"] == 0


@pytest.mark.asyncio
async def test_missing_bundle_falls_back_to_english(client) -> None:
    from news_api.platform.db import execute

    await add_article(industry="financial", language="en", title="English fallback story")
    await execute(
        "UPDATE sources SET enabled = FALSE WHERE language = 'es' AND industry_id = "
        "(SELECT id FROM industries WHERE slug = 'financial')"
    )
    response = await client.get("/v1/news/bundle?industry=financial&locale=es")
    assert response.status_code == 200
    body = response.json()
    assert body["data"]["language"] == "en"
    assert body["meta"]["fallback"] is True
    assert body["meta"]["language"] == "en"
    assert body["data"]["items"][0]["title"] == "English fallback story"


@pytest.mark.asyncio
async def test_bundle_language_gate(client) -> None:
    await add_article(title="English only", language="en", canonical_suffix="-en")
    await add_article(title="Spanish only", language="es", canonical_suffix="-es")
    english = (await client.get("/v1/news/bundle?industry=legal&locale=en")).json()["data"]
    spanish = (await client.get("/v1/news/bundle?industry=legal&locale=es")).json()["data"]
    assert {item["title"] for item in english["items"]} == {"English only"}
    assert {item["title"] for item in spanish["items"]} == {"Spanish only"}


@pytest.mark.asyncio
async def test_bundle_is_channel_isolated(client) -> None:
    await add_article(industry="legal", title="Same story", canonical_suffix="-iso")
    await add_article(industry="financial", title="Same story", canonical_suffix="-iso")
    legal = (await client.get("/v1/news/bundle?industry=legal&locale=en")).json()["data"]
    financial = (await client.get("/v1/news/bundle?industry=financial&locale=en")).json()["data"]
    assert legal["industry"]["slug"] == "legal"
    assert financial["industry"]["slug"] == "financial"
    assert all(item["title"] == "Same story" for item in legal["items"])
    assert all(item["title"] == "Same story" for item in financial["items"])
    assert {item["id"] for item in legal["items"]}.isdisjoint(
        {item["id"] for item in financial["items"]}
    )


@pytest.mark.asyncio
async def test_feed_cards_expose_ranking_inputs(client, admin_client) -> None:
    ranked = await add_article(title="Ranked story", canonical_suffix="-rk", score=2.5)
    pinned = await add_article(title="Pinned story", canonical_suffix="-pn", score=1.0)
    await admin_client.post(
        "/v1/admin/pins", json={"article_id": pinned["id"], "position": 1, "weight": 5}
    )
    items = (await client.get("/v1/news/bundle?industry=legal&locale=en")).json()["data"]["items"]
    by_id = {item["id"]: item for item in items}
    assert by_id[ranked["id"]]["pinned"] is False
    assert by_id[pinned["id"]]["pinned"] is True
    assert isinstance(by_id[ranked["id"]]["score"], float)
    assert by_id[ranked["id"]]["fetched_at"].endswith("Z")


@pytest.mark.asyncio
async def test_bundle_prioritizes_summaries_before_pins_and_score(client, admin_client) -> None:
    unsummarized = await add_article(
        title="High score unsummarized", canonical_suffix="-summary-priority-no", score=100
    )
    summarized = await add_article(
        title="Low score summarized",
        canonical_suffix="-summary-priority-yes",
        score=0.1,
    )
    from news_api.articles.infrastructure.repo import set_summary

    await set_summary(
        summarized["id"],
        "A complete summary of the source article.",
        source="partner",
        language="en",
    )
    await admin_client.post(
        "/v1/admin/pins", json={"article_id": unsummarized["id"], "position": 1, "weight": 5}
    )

    items = (await client.get("/v1/news/bundle?industry=legal&locale=en")).json()["data"]["items"]
    ids = [item["id"] for item in items]

    assert ids.index(summarized["id"]) < ids.index(unsummarized["id"])
