"""The partner flow never buys tokens: summaries are the partner's own work."""

from __future__ import annotations

import pytest

from news_api.articles.application import source_text as queue
from news_api.articles.infrastructure.ai_client import AIClient
from news_api.articles.infrastructure.page_fetcher import PageResult
from news_api.platform.settings import get_settings
from tests.contract.test_partner_articles import BASE, headers, make_key
from tests.helpers import add_article


@pytest.fixture
def ai_calls(monkeypatch) -> list[str]:
    """Switch AI fully on, so only the code path itself can keep it unused."""
    settings = get_settings()
    monkeypatch.setattr(settings, "ai_enabled", True)
    monkeypatch.setattr(settings, "ai_api_key", "sk-test-not-real")
    monkeypatch.setattr(settings, "ai_offpeak_only", False)
    calls: list[str] = []

    def refuse(self, *_args, **_kwargs) -> None:
        calls.append("AIClient")
        raise AssertionError("the partner flow built an AI client")

    monkeypatch.setattr(AIClient, "__init__", refuse)
    return calls


@pytest.mark.asyncio
async def test_partner_flow_never_builds_an_ai_client(client, ai_calls, monkeypatch) -> None:
    async def page(url: str, **_kwargs) -> PageResult:
        return PageResult("ok", text="Fetched article body for processing.")

    monkeypatch.setattr(queue, "fetch_page_text", page)
    key = headers(await make_key(["articles:read", "articles:write"]))
    article = await add_article()
    url = f"{BASE}/{article['id']}"

    assert (await client.get(BASE, headers=key)).status_code == 200
    assert (await client.get(f"{BASE}/counts", headers=key)).status_code == 200
    assert (await client.post(f"{url}/source-text?defer=true", headers=key)).status_code == 202
    assert await queue.process_due(limit=1) == {"ok": 1}
    detail = (await client.get(url, headers=key)).json()["data"]
    written = await client.patch(
        url,
        headers=key,
        json={
            "summary": "The partner wrote this summary.",
            "summary_language": "en",
            "expected_revision": detail["revision"],
        },
    )
    assert written.status_code == 200
    assert written.json()["data"]["summary_source"] == "partner"
    assert ai_calls == []
