# Partner article API — integration guide

**Audience:** a third-party system that downloads articles, parses them and writes the result back.
**Contract:** `.work/features/partner-article-api/20261130-SPEC.md` · **Interactive docs:** `/v1/docs`

## 1. Concepts

| Term | Meaning |
|------|---------|
| Article | One downloaded item: title, link, excerpt, publisher, channel (`industry`), language. |
| `status` | Publication state: `draft`, `published`, `hidden`, `archived`. |
| `processing` | Work state, derived from what is stored. |
| `revision` | Counter that grows with every partner write. |

`processing` values:

| Value | Content | Summary |
|-------|---------|---------|
| `new` | no | no |
| `parsed` | yes | no |
| `summarized` | no | yes (AI, editor or partner) |
| `ready` | yes | yes |

Base URL: your deployment's API host (dev: the port printed by `./bin/start.sh --env dev status`). All paths below start with `/v1/partner/articles`.

## 2. Get a key

An operator issues a key; the plaintext is shown once. Scopes: `articles:read`, `articles:write`.

**Admin UI (recommended):** sign in at `/admin`, open the **API keys** tab, enter a label and a rate limit, keep **Partner articles: read** and **write back** ticked, and press Create. Copy the key from the panel; it also shows a ready-to-run `curl` against `<your-web-host>/api/proxy/v1/partner/articles`. The web host forwards `X-API-Key` and `PATCH`, so a client can use that URL; the list shows each key's scopes, last use and revoked state, and **Revoke** disables it.

```bash
# CLI (inside the api container)
python -m news_api.cli create-key --label acme --scope articles:read --scope articles:write

# or admin API (signed-in operator session + CSRF header)
POST /v1/admin/api-keys   {"label":"acme","scopes":["articles:read","articles:write"],"rate_limit":600}
```

Send it on every request: `X-API-Key: sn_live_…`. Keep it server-side. A key with only `read` (the public scope) is rejected here, and partner keys are rejected on public routes. Revoke with `DELETE /v1/admin/api-keys/{id}`.

## 3. Find work

```bash
curl -H "X-API-Key: $KEY" \
  "$API/v1/partner/articles?processing=new&status=published&industry=legal&language=en&limit=50"
```

| Filter | Value |
|--------|-------|
| `industry` | channel slug |
| `language` | `en` or `es` |
| `status` | `draft` `published` `hidden` `archived` |
| `processing` | `new` `parsed` `summarized` `ready` |
| `publisher` | exact name, case-insensitive |
| `source_id` | source UUID |
| `q` | text search, 3–64 characters |
| `published_from`, `published_to` | ISO-8601; `from` inclusive, `to` exclusive |
| `updated_since` | ISO-8601; only rows changed after it |
| `limit`, `cursor` | 1–100 (default 50); cursor from `meta.next_cursor` |

Response:

```json
{"data":[{"id":"99aabc53-…","industry":"legal","language":"es","title":"…","url":"https://…",
  "publisher":"…","published_at":"…","fetched_at":"…","updated_at":"…","status":"published",
  "processing":"new","summary_source":null,"source_id":"…","revision":1}],
 "meta":{"count":1,"next_cursor":"eyJ2IjoxLC…"}}
```

The list never carries content. Results are ordered by `updated_at` ascending, so follow `next_cursor` until it is `null`. To sync changes, remember the largest `updated_at` you saw and pass it as `updated_since` next time. The feed refresh also bumps `updated_at` when it re-fetches an article.

Counts by state, same filters (except `limit`/`cursor`):

```bash
curl -H "X-API-Key: $KEY" "$API/v1/partner/articles/counts?industry=legal"
# {"data":{"new":480,"parsed":0,"summarized":865,"ready":0,"total":1345}}
```

## 4. Read one article

`GET /v1/partner/articles/{id}` returns the list fields plus `excerpt`, `summary`, `summary_language`, `content`, `content_updated_at`, and an `ETag` equal to the revision. Download the page at `url` yourself; the API stores the result, it does not fetch the page for you. Respect the publisher's terms for the content you fetch.

## 5. Write back

```bash
curl -X PATCH -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
  "$API/v1/partner/articles/$ID" \
  -d '{"title":"Clean title","content":"Full parsed text…","summary":"Two sentences.","expected_revision":1}'
```

| Field | Rule |
|-------|------|
| `title` | optional, ≤ 500 characters |
| `content` | optional, ≤ 500,000 characters |
| `summary` | optional, ≤ 4,000 characters; stored with `summary_source="partner"` |
| `summary_language` | optional `en`/`es`, only with `summary`; defaults to the article language |
| `expected_revision` | optional; the write fails with 409 if the article moved on |

Send at least one of title, content, summary. Omitted fields stay as they are. Text is trimmed; empty strings and NUL characters are refused (422). Unknown fields are refused. The reply is the updated article (detail form) with the new `revision` and `processing`.

Effects: a partner title survives later feed refreshes; a partner summary is never replaced by ingestion or an AI reset; the summary becomes visible on public channel pages. Content is never shown publicly. Each write is audited.

## 5b. Get the page text for processing (on request)

The API does not hold article text by default. Ask for it when your worker is about to process an article:

```bash
curl -X POST -H "X-API-Key: $KEY" "$API/v1/partner/articles/$ID/source-text"
```

The request is recorded in a durable queue and the page is downloaded politely (robots.txt, per-host pacing, bot User-Agent, one page per host at a time). The text is extracted without AI and kept for **7 days**. One download is tried immediately; if the host's pacing does not allow it yet, the API answers **`202`** and a background worker finishes it. Pass `?defer=true` to only queue it.

| Response | Meaning |
|----------|---------|
| `200`, `source_text_status: ok` | text is in `source_text` |
| `200`, `blocked` | robots.txt, the publisher or an anti-bot page said no (final) |
| `200`, `skipped` | proprietary source, headline and link only (final) |
| `200`, `failed` | gave up after 4 tries or 24h, reason in `source_text_error` (final until `?refresh=true`) |
| `202`, `pending` | queued; `Retry-After` and `source_text_next_attempt_at` say when the next try is due |

Fields: `source_text`, `source_text_status` (also `expired` once the window ends), `source_text_error`, `source_text_origin` (`feed` or `page`), `source_text_attempts`, `source_text_requested_at`, `source_text_next_attempt_at`, `source_text_fetched_at`, `source_text_expires_at`. Being paced by our own host limiter costs no attempt; a publisher's 429/503 or a transient error does, with backoff of 5, 10, 20 minutes.

Find what is ready without polling each article: `GET /v1/partner/articles?source_text=ok` (also `pending`, `blocked`, `failed`, `skipped`, `none`); every list item carries `source_text_status`. Typical worker loop: `POST` once per article, then read it (or list `source_text=ok`) on your own schedule. Do not re-POST a `pending` article: it is idempotent but pointless.

Script-rendered pages are handled without running scripts: if the HTML has no text the API reads article data embedded in the page (JSON-LD, `__NEXT_DATA__`), then the page's AMP version. Paywalled or login-only pages return `blocked` or `failed`.

Needs the `articles:write` key. A fresh result is returned from storage without contacting the publisher; `?refresh=true` asks again. The text is for processing only: it never changes `processing`, is not in list results, is purged after expiry and is never shown on the public site. Your worker then PATCHes its summary back as in section 5.

### Where the text comes from (one request per article)

When a publisher's feed already carries the full article (`content:encoded`, Atom `content`, JSON Feed `content_html`), ingest keeps that text as the temporary `source_text` (`source_text_origin: "feed"`) and the publisher's site is never contacted. `POST .../source-text` then returns it from storage. Only articles whose feed carries a teaser are downloaded from the page (`source_text_origin: "page"`), once, and the result (including a refusal) is cached for the retention window. Call `POST` once per article and read `source_text_status`; do not poll it in a loop. `http://` article links are fetched over `https://`; if a publisher cannot be reached that way, the status is `failed` with a plain reason.

## 6. Errors

Errors are RFC 7807 JSON (`type`, `title`, `status`, `detail`, `instance`).

| Status | `type` ends with | Cause |
|--------|------------------|-------|
| 400 | `invalid-query` / `invalid-cursor` | bad filter, limit, timestamp or cursor |
| 401 | `unauthorized` / `invalid-key` | missing, malformed, unknown or revoked key |
| 403 | `forbidden` | key lacks the scope |
| 404 | `not-found` | no such article |
| 409 | `conflict` | `expected_revision` is stale — re-read, merge, retry |
| 422 | `validation` | bad body |
| 429 | `rate-limited` | slow down; honour `Retry-After` |

Rate limit is per key (`rate_limit` per minute); headers `RateLimit-Limit`, `RateLimit-Remaining`, `RateLimit-Reset`.

## 7. Reference worker (Python)

```python
import httpx

API, KEY = "https://api.example.com", "sn_live_…"
H = {"X-API-Key": KEY}

def pending(client):
    cursor = None
    while True:
        params = {"processing": "new", "status": "published", "limit": 100}
        if cursor:
            params["cursor"] = cursor
        body = client.get(f"{API}/v1/partner/articles", params=params, headers=H).json()
        yield from body["data"]
        cursor = body["meta"]["next_cursor"]
        if not cursor:
            return

with httpx.Client(timeout=30) as client:
    for item in pending(client):
        text = my_parser(item["url"])             # your download + parse
        reply = client.patch(
            f"{API}/v1/partner/articles/{item['id']}", headers=H,
            json={"content": text, "summary": my_summary(text),
                  "expected_revision": item["revision"]},
        )
        if reply.status_code == 409:
            continue                              # changed meanwhile; picked up next pass
        reply.raise_for_status()
```

Operational tips: write once per article (a write bumps `revision` even if the text is identical); back off on 429; filter `processing=parsed` to finish articles that still lack a summary.

## 8. Operator notes

- Migration `024_partner_article_api.sql` runs at API start and is idempotent.
- Public responses use HTTP caching (ETag/Cache-Control), so a new summary can take a moment to reach readers.
- This feature makes no AI provider call and does not depend on `AI_ENABLED`.
