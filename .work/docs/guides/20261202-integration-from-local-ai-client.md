# Article brief integration

**Status:** Part two checked against Herald Fox and exercised with the real client on 2026-12-02. Part one was not run.
**Needs:** the backlog limit under "Known limits" measured on production.

Two directions cross this boundary. A caller sends a file to Article brief and gets text back.
Article brief calls out to Herald Fox: it lists partner articles, reads them, asks for page text,
and writes one summary. Both directions are specified here.

| Direction | Credential | Header |
| --- | --- | --- |
| Caller → Article brief | The API token | `Authorization: Bearer <token>` |
| Article brief → Herald Fox | A partner API key | `X-API-Key: sn_live_…` |

The two are unrelated. The partner key never reaches a caller, and the API token never reaches
Herald Fox.

# Part one — calling Article brief

Two ways to reach the same API. Both require the bearer token. The token is not the password for
the page at `http://127.0.0.1:8788`.

| From | Base URL | TLS |
| --- | --- | --- |
| This LAN | `https://192.168.100.5:31281` | The certificate in the client bundle. It names `brief` and `127.0.0.1`. |
| The internet | `https://server.aiepic.app` | Cloudflare. Use the system trust store. Do not send the home certificate as the only CA. |

`cloudflared.service` on this computer publishes the internet name. If this computer is asleep, that
name stops answering until the computer wakes. A magic packet still has to come from inside
`192.168.100.0/24`.

Every path below is served on both addresses: `/healthz`, `/v1/state`, `/v1/documents`,
`/v1/articles`, `/v1/ocr`, `/v1/summarize`, `/v1/chat/completions`, and `/chat/completions`. All of
them need the token. `/login`, `/account`, `/logout`, `/v1/retry`, `/v1/pause`, `/v1/stop`,
`/v1/force`, and the queue page exist only on `127.0.0.1:8788` and answer 404 anywhere else.

## Token

On this computer the token is the `TOKEN=` line in `~/.config/brief/config.env`.

To hand a copy to another machine:

```bash
python3 -m brief export-client
```

That writes `~/.config/brief/remote-bundle/` with `client.py`, `cert.pem`, `brief.env`, and a
`README.txt`. `brief.env` holds five keys:

```
BRIEF_URL=https://<host>:31281
BRIEF_TOKEN=<the token>
BRIEF_CA=./cert.pem
BRIEF_MAC=<the Ethernet address>
BRIEF_WOL_PORT=9
```

Copy the folder. Do not put the token in a browser.

**Check `BRIEF_URL` before you use the bundle.** `export-client` picks the host as the router's
mapped address, else the address this computer sees itself as on the internet, else the LAN address.
On this network UPnP does not answer and the ISP's NAT sits in front of the router, so the exported
URL is usually the public address, which cannot receive an inbound call. For a LAN caller, set it
by hand:

```bash
BRIEF_URL=https://192.168.100.5:31281
```

Leave the rest of `brief.env` as exported. `BRIEF_CA=./cert.pem` makes `client.py` trust the home
certificate and skip the name check, which is what the LAN address needs.

For an internet caller, point the URL at Cloudflare, do not force the home certificate, and turn the
wake packet off — a magic packet aimed at a Cloudflare address does nothing and only burns the wake
window:

```bash
BRIEF_URL=https://server.aiepic.app
BRIEF_TOKEN=<the token>
BRIEF_WOL=0
# leave BRIEF_CA unset
```

`python3 -m brief rotate-token` replaces the token. Export the folder again and update every caller.

## See that it is awake

The token is required. `GET /healthz` and `GET /v1/state` are open without one only on
`http://127.0.0.1:8788`, from this computer.

```bash
curl -fsS https://server.aiepic.app/healthz -H "Authorization: Bearer $TOKEN"
curl -kfsS https://192.168.100.5:31281/healthz -H "Authorization: Bearer $TOKEN"
curl -fsS http://127.0.0.1:8788/healthz
```

`-k` is only for the LAN address, because the certificate does not list `192.168.100.5`. `client.py`
trusts `cert.pem` and skips that name check.

A live reply looks like:

```json
{"ok": true, "state": "working", "sleep_ok": false}
```

`state` is `preparing`, `working`, `completed`, or `idle`. `/v1/state` returns the same `state` plus
`sleep_ok`, `interrupt_ok`, `idle_in_seconds`, `settle_seconds`, which model servers are up, the
queue step and the article in progress, the pause and stop flags, `empty_polls` against
`empty_target`, `last_error`, `outbox`, `last_poll`, and the recent result rows.

## Extract a document

`POST /v1/documents`

| Field | Required | Meaning |
| --- | --- | --- |
| `file` | yes | Base64 of the file bytes. A `data:` prefix is stripped. `content` is accepted as an alias. |
| `filename` | no | Real suffix, such as `report.pdf` or `scan.tiff`. `name` is accepted as an alias. |
| `mode` | yes | `stir`, `force`, or `slow` |
| `task` | no | `text` (default), `table`, or `figure`, for pictures that are read with OCR |
| `summarize` | no | `true` runs a Qwen summary after the text is ready |
| `title` | no | Used only when `summarize` is true. Defaults to `filename`, then to `Document`. |
| `language` | no | Used only when `summarize` is true. `en` or `es` picks that one language; anything else produces both. |

The format is taken from the bytes first and from `filename` second. A PDF, a PNG, a JPEG, a GIF, a
WEBP, a TIFF, a BMP, an RTF, a legacy `.doc` / `.xls` / `.ppt`, a ZIP-based Office or OpenDocument
file, an HTML file that opens with a doctype or `<html`, and an unnamed file that looks like text are
all recognized without a name. Send `filename` anyway: `.txt`, `.md`, `.csv`, `.log`, a flat `.fodt`,
and the Pillow formats with no magic byte checked here — PPM, AVIF, JPEG 2000 — are decided by the
suffix alone.

Word text (`.docx`, `.docm`), OpenDocument text (`.odt`, `.ott`, `.fodt`), HTML, and plain text are
read on the CPU. `.doc`, `.dot`, `.docm`, `.ppt`, `.pptx`, `.pps`, `.ppsx`, `.pot`, `.potx`, `.xls`,
`.xlsx`, `.xlsm`, `.xlt`, `.xltx`, `.odp`, `.fodp`, `.ods`, `.fods`, `.rtf`, and `.wpd` are converted
to PDF by LibreOffice, then read. A PDF keeps its own words and inserts the text of each picture in
reading order. Raster images that Pillow opens are read with GLM-OCR, at most 8 per call. There is no
file-size cap. A document call may run for 2 hours. Video and a password-protected file are refused.
HEIC is refused as long as no HEIF plugin is installed in the API's Python; adding `pillow-heif`
would make it a supported image format.

PNG, JPEG, GIF, WEBP, and TIFF are sent to the OCR model as they arrived. Every other raster format
is drawn as PNG first, and a multi-frame GIF or TIFF is split into frames, one OCR call each, up to
8. Each picture is read with `max_tokens` 2048, so a dense full page or a wide table is cut at that
point.

### What is silently skipped

Not every picture in a document is read. These filters are in the extraction path and produce no
error and no entry in `ocr`:

| Where | Skipped |
| --- | --- |
| Word and OpenDocument | Any embedded picture smaller than 15,000 bytes. Logos, rules, and small charts go unread. |
| PDF | Any picture under 32 × 32 pixels. |
| PDF | Any picture covering more than 85% of a page that already has text — a full-page scan behind a text layer. |
| Word and OpenDocument | Any embedded picture whose format is not PNG, JPEG, GIF, WEBP, TIFF, or BMP. |
| Every format | Everything past the first 8 pictures. `truncated` reports this, except on a PDF with no readable text, where it counts pages instead. |

### Wait for the article already running

`mode` `stir`. The summary on the GPU is allowed to finish. The queue does not start another
article. Extraction starts after that. The whole call, including that wait, may take 2 hours. If it
is still not finished then, the call returns HTTP 429.

```bash
python3 client.py --document report.pdf --mode stir
```

```bash
B64=$(base64 -w 0 report.pdf)
curl -fsS https://server.aiepic.app/v1/documents \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"filename\":\"report.pdf\",\"mode\":\"stir\",\"file\":\"$B64\"}"
```

The same body against the LAN:

```bash
curl -kfsS \
  https://192.168.100.5:31281/v1/documents \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"filename\":\"report.pdf\",\"mode\":\"stir\",\"file\":\"$B64\"}"
```

### Wait until the process is idle

`mode` `slow`. The queue keeps summarizing. Extraction starts only after the work state is `idle`:
nothing is in progress, and the settle window after the last article has passed. The call may take 2
hours. If the process is still busy then, the call returns HTTP 429.

```bash
python3 client.py --document report.pdf --mode slow
```

### Take the GPU now

`mode` `force`. The summary in progress is cut off and is not saved. That article stays eligible and
the queue runs it again after the document reply. Use this when the document should not wait.

```bash
python3 client.py --document scan.tiff --mode force
```

## What comes back

```json
{
  "text": "The harbor ferry carried 1200 people.\n\nFIGURE TEXT\n\nThe evening sailing leaves at 18:00.",
  "kind": "pdf",
  "pages": 1,
  "ocr": ["page 1"],
  "truncated": false,
  "model": "glm-ocr",
  "elapsed_ms": 42000
}
```

`text` is the document in reading order. On a PDF, and in an ODT file, words from a picture are
placed where the picture sits. In a Word file, picture text is appended after the body.

`kind` is `pdf`, `docx`, `odt`, `text`, `html`, or `image` — except for a file that went through
LibreOffice, where it is the lowercase suffix that was sent (`pptx`, `xls`, `rtf`, and so on, or
`bin` when no `filename` was given). `pages` is a real page count only for a PDF and for a converted
Office file. A Word file, an OpenDocument file, HTML, plain text, and a single image all report `1`;
a multi-frame image reports its frame count.

`ocr` lists the pictures that were *sent* to the OCR model, not the ones that came back with text; a
picture the model read as blank still appears. On a PDF the label is the page number, so two pictures
on one page both appear as `"page 1"`. The list can contain repeats and is not a count of pictures.
On Word and OpenDocument files the labels are `image 1`, `image 2`, and so on.

`model` is `glm-ocr` when a picture was sent, and `null` when the file was text only. `truncated`
means the 8-picture cap was reached — except on a PDF with no readable text, where every page is
treated as one picture and it means more than 8 pages.

Qwen and GLM-OCR do not fit on the GPU together. A text file does not unload Qwen. A picture stops
Qwen, reads the picture, and the queue loads Qwen again for the next article.

## Also summarize

`"summarize": true` runs a summary after the text is ready. That step loads Qwen, so a call that both
reads pictures and summarizes switches models twice, under the same `mode`. With no `language`, or a
`language` that is not `en` or `es`, it writes an English and a Spanish summary. With
`"language": "en"` it writes English only.

```bash
python3 client.py --document report.pdf --mode stir --summarize
```

The reply adds `summaries`, `summary_status`, and `summary_model`. `summaries` has one key per
language produced.

## Errors

| HTTP | Meaning |
| --- | --- |
| 401 | Missing or wrong token |
| 400 | `mode` is not `stir`, `force`, or `slow`; `task` is not `text`, `table`, or `figure`; the file is empty or is not valid base64; or it is not a document or image this computer can open. The body carries the reason, which for a conversion failure includes up to 200 characters of the converter's own stderr. |
| 409 | Stop was pressed while the document was running. Nothing was saved |
| 429 | `stir` or `slow` waited 2 hours and the process was still busy |
| 500 | The extraction itself failed — a model error that was not a connection failure, or a bug |
| 503 | The model server did not answer |

A call with no token is rejected on both addresses, including `/healthz`. Send a normal
`User-Agent`. Cloudflare answers `error code: 1010` when the agent is the bare Python default.
`client.py` sends `brief-client`.

The 2-hour budget is proven on the LAN address. It has not been run end to end through Cloudflare,
whose proxy gives up on a slow origin well before 2 hours and answers `524`. `client.py` retries on
429, 502, 503, and 504, and does not retry a 524. An internet caller with a long document should
expect the call to fail at the proxy, not at this computer.

## Other inbound calls

`/v1/documents` is the extract path. The rest of the surface is here for completeness; all of it
needs the same bearer token.

| Method and path | Body | Reply |
| --- | --- | --- |
| `GET /healthz` | — | `{ok, state, sleep_ok}` |
| `GET /v1/state` | — | The full work state |
| `POST /v1/articles` | `url` and/or `content`/`text`, optional `title`, `publisher`, `languages` | `title`, `url`, `publisher`, `published_at`, `language`, `excerpt`, `summaries.en`, `summaries.es`, `summary_status` |
| `POST /v1/ocr` | base64 `image`, optional `task` | `{text, task, model, elapsed_ms}`. Image cap 8 MB, body cap 12 MB. |
| `POST /v1/chat/completions`, `POST /chat/completions` | OpenAI messages. `stream` must be absent or false. | OpenAI chat completion. Body cap 1.5 MB. |
| `POST /v1/summarize` | `text` or `url`, `length`, `format` | `{summary, model, chunks, elapsed_ms}` |

The chat path accepts OpenAI-style callers. Herald Fox production does not call it: its own AI is switched off. Two limits are applied silently and are worth knowing before
you point a deployment here: `max_tokens` is clamped to between 16 and 1600, and the context is fixed
at 4096. The `model` in the reply is always this computer's configured summary model, whatever the
request asked for, so a caller cannot detect a wrong `AI_MODEL` from the response.

# Part two — every call Article brief makes to Herald Fox

## Who does the AI work

Article brief does all summarizing, on its own models. Herald Fox fetches feeds, stores articles and
temporary source text, accepts the summary and publishes it. None of the four routes below builds an
AI client, even with `AI_ENABLED=true` (`apps/api/tests/contract/test_partner_ai_free.py`). Run Herald
Fox with `AI_ENABLED=false` and an empty `AI_API_KEY`: feed ingestion continues and articles keep
their excerpt until a summary arrives. A later feed refresh does not overwrite a partner summary.

Article brief is a partner of the Herald Fox partner article API. It pulls work, it does not receive
it. The whole outbound surface is four routes under one prefix, and nothing else: no other host is
called, and this computer never downloads a publisher page.

```
GET  {base}/v1/partner/articles
GET  {base}/v1/partner/articles/{id}
POST {base}/v1/partner/articles/{id}/source-text
PATCH {base}/v1/partner/articles/{id}
```

`{base}` is the endpoint's `base_url` from `~/.config/brief/endpoints.json`, in production
`https://heraldfox.com`. That file is mode `0600` and holds the key. `base_url` must be `https`, or
`http` on `127.0.0.1` or `localhost`; anything else is refused at load.

```bash
python3 -m brief endpoints add --name herald --url https://heraldfox.com --token "$KEY"
python3 -m brief endpoints list
python3 -m brief endpoints remove --name herald
```

`--industry` and `--language` (`en` or `es`) narrow the list. `list` prints names and URLs only.
Nothing is polled until at least one endpoint is saved.

## Transport rules

Every call goes through one function and obeys the same rules.

| Rule | Value |
| --- | --- |
| Headers | `X-API-Key: <key>`, `Accept: application/json`, and `Content-Type: application/json` when there is a body |
| Redirects | Refused. A 3xx is an endpoint error, not a follow. |
| Timeout | 20 seconds, except `POST …/source-text`, which gets 90 |
| Response body | Unwrapped from `{"data": …}` before use |
| `Retry-After` | Read on any response. A 202 without it is treated as 30 seconds; a 429 without it as 60. |
| Error text | Taken from the `detail` field of the problem document, first 300 characters |
| Response shape expected | `{type, title, status, detail, instance, request_id}` on errors |

The key needs two scopes: `articles:read` for both GET routes, `articles:write` for the POST and the
PATCH. Herald Fox answers 401 when the header is missing or the key is unknown, disabled, or does not
start with `sn_live_`, and 403 when the key lacks the scope. Each key has its own rate limit —
600 requests per 60 seconds unless the key carries a lower or higher one, capped at 10,000 — and
429 with `Retry-After` past it. Article brief honours that wait and does not retry inside it.

## Call 1 — list articles

```
GET {base}/v1/partner/articles?processing=<parsed|new>&status=published&limit=100
                              [&source_text=<ok|none>][&industry=<slug>][&language=<en|es>]
                              [&cursor=<opaque>]
```

Three walks run per endpoint per pass, in this order, and the pass stops early:

| # | Query | What it is looking for | Cap |
| --- | --- | --- | --- |
| 1 | `processing=parsed` | A partner wrote `content`, no summary yet | up to the batch limit |
| 2 | `processing=new&source_text=ok` | No content and no summary, but source text from the feed or the page is stored | up to what is left |
| 3 | `processing=new&source_text=none` | Nothing stored; a download has to be asked for | at most 4 |

Walk 3 is skipped entirely when walk 1 or 2 found anything. Stored text always comes before a new
download.

`limit=100` is the server's own maximum. Each walk follows `meta.next_cursor` for as many pages as it
needs, up to 40 pages, and stops as soon as it has enough rows that pass the local age and cooldown
filters — so walk 3 usually reads one page of 100 and keeps 4. `status=published` is always sent.
`industry` and `language` are sent only when they were saved on the endpoint.

The server rejects any parameter outside its own list with a 400. The accepted set is `industry`,
`language`, `status`, `processing`, `source_text`, `publisher`, `source_id`, `q`, `published_from`,
`published_to`, `updated_since`, `limit`, `cursor`. Article brief sends six of them and never sends
`q`, `publisher`, `source_id`, or a date bound.

A list row carries no text:

```
id, industry, language, title, url, publisher, published_at, fetched_at, updated_at,
status, processing, source_text_status, summary_source, source_id, revision, score
```

No `excerpt`, no `summary`, no `content`, no `source_text`. Those come only from call 2.

`processing` and `source_text_status` are computed per request, not stored columns:

| `processing` | Means |
| --- | --- |
| `ready` | Has content and a summary. Skipped. |
| `parsed` | Has content, no summary. Walk 1. |
| `summarized` | Has a summary, no content. Not listed by Article brief. |
| `new` | Has neither. Walks 2 and 3, split by `source_text`. |

| `source_text_status` | Means |
| --- | --- |
| `null` | Never requested |
| `pending` | Queued behind the host's pacing |
| `ok` | Stored and inside the retention window |
| `expired` | Was stored, the retention window elapsed. The text is returned as `null`. |
| `blocked` | Robots or the publisher said no |
| `skipped` | Headline-only licence |
| `failed` | Gave up, with a reason in `source_text_error` |

`none` is a `source_text` filter value only; a row never reports it.

`expired` is derived from the retention window (7 days by default) and appears in responses, but it is
not an accepted value for the `source_text` filter — asking for it is a 400. Filtering
`source_text=none` matches a `null` state **or** an `expired` one, which is what walk 3 relies on.

Before any further call, a row is dropped when it is cooling down locally or older than
`ARTICLE_MAX_AGE_DAYS` (3 by default). A row with no `published_at` is kept.

## Call 2 — read one article

```
GET {base}/v1/partner/articles/{id}
```

The reply adds the text fields to the row:

```
excerpt, summary, summary_language, content, content_updated_at,
source_text, source_text_error, source_text_origin, source_text_attempts,
source_text_requested_at, source_text_next_attempt_at,
source_text_fetched_at, source_text_expires_at
```

`source_text` is `null` once the retention window has elapsed. `source_text_next_attempt_at` is
populated only while the state is `pending`. The response carries `ETag: "<revision>"` and
`Cache-Control: no-store`. Article brief does not send `If-None-Match` and does not cache; it reads
the revision out of the body.

This is the most frequent call. It is made:

- for every `processing=parsed` row, to get the stored text to summarize;
- for every `processing=new&source_text=ok` row, to get the stored text;
- for a row in the `expired` state, to see whether the refusal behind it is final;
- **immediately before every summary write**, to re-check the revision and whether a summary already
  exists;
- after a 409, to get the new revision;
- for **Retry this** on the local page, to decide what that article now needs;
- for up to 20 recent failed rows on the local page each pass, to replace a vague "could not fetch"
  line with the server's real state.

A non-200 here raises and the article is skipped with the server's `detail` as the reason.

## Call 3 — ask for page text

```
POST {base}/v1/partner/articles/{id}/source-text[?defer=true][&refresh=true]
```

Needs `articles:write`, 90 second timeout, empty body.

| Query | When it is sent |
| --- | --- |
| `defer=true` | The normal pass. Queue the request, do not download now. |
| no `defer` | A forced "now" read, and a row from an older server shape with no `source_text_status` field at all. The host tries one download inside this request. |
| `refresh=true` | **Retry this** on the local page, and an `expired` row whose last error was not a refusal. Asks again on purpose. |

`refresh` and `defer` are the only accepted parameters; anything else is a 400.

The reply is the full detail body from call 2, classified by `source_text_status`:

| Reply | Article brief does |
| --- | --- |
| `200`, `ok`, text at least 40 characters | Summarize it |
| `200`, `ok`, text under 40 characters | Skip: "Herald Fox could not fetch the article: …" |
| `200`, `blocked` / `skipped` / `failed` | Final. Held 6 hours, and not asked again until **Retry this** |
| `202` | Wait for the later of `Retry-After` and `source_text_next_attempt_at`, floor 5 seconds |

A pending reply is always `202`. Herald Fox reuses a stored result, gives up on a request that has
waited 24 hours, and stops after 4 spent attempts; waiting for its own host pacing spends none. A result already in storage is returned from storage without a new download unless
`refresh=true` is sent.

Article brief does not post again while a request is `pending`, `blocked`, `failed`, or `skipped`.

## Call 4 — write the summary

```
PATCH {base}/v1/partner/articles/{id}
```

Needs `articles:write`. This is the only write, and the body is only ever these three keys:

```json
{
  "summary": "…",
  "summary_language": "en",
  "expected_revision": 41
}
```

The server forbids unknown fields. `title` and `content` are accepted. Article brief never
writes `content` — the page text stays on this computer and is not pushed back. It never writes
`title`. The title on every channel stays the one already stored. A summary write does not replace it.

Constraints on the server: `summary` at most 4,000 characters, non-empty, no NUL byte;
`summary_language` exactly `en` or `es`; `expected_revision` at least 1; and at least one of `title`,
`content`, `summary` must be present. `summary_language` without `summary` is a validation error.

Before the PATCH, Article brief re-reads the article (call 2) and then:

- if the article is no longer `status: published`, it does not write and records "The article is no
  longer published";
- if a non-empty `summary` is already stored, it does not write and treats the article as done;
- otherwise it replaces `expected_revision` with the revision it just read, so the write is against
  current state rather than the revision from the list page.

On success the server bumps `revision`, sets `summary_source` to `partner`, increments
`summary_version`, stamps `updated_at` and `partner_updated_at`, and returns the full detail body
with a fresh `ETag`.

A revision mismatch is a 409. Article brief retries once: read the article, re-PATCH the same summary
with the new revision. If the article now has a summary, or is no longer published, or has moved to
`ready` or `summarized`, the retry is dropped as satisfied.

The body is staged in `~/.config/brief/outbox/<endpoint>/<article id>.json` **before** the request
and deleted only on a 2xx or a handled 409. The outbox is flushed at the top of every pass, before
any list call, so a write that failed on the network is posted again without running the model a
second time. An unsent outbox item keeps sleep disarmed.

## The call it does not make

`GET {base}/v1/partner/articles/counts` exists and returns per-`processing` counts plus a total.
Article brief never calls it. Nothing else under `/v1/partner/` is called either.

## What one poll pass costs

A pass runs only while the work state is `idle`, every `poll_seconds` (60 by default). In order:

1. **Flush the outbox.** Per pending item: one GET, then one PATCH. A 409 adds a second GET and a
   second PATCH. If any item cannot be sent, the pass stops here.
2. **Correct stale failures.** Up to 20 GETs against the first endpoint only, for recent rows whose
   recorded reason was a bare fetch failure.
3. **List.** One to three GETs per endpoint, plus one more per page followed.
4. **Work the batch**, at most `batch_limit` articles (8 by default), one at a time:
   - a `parsed` or stored-text article: one GET, the model, one GET, one PATCH — four calls;
   - an article that needs a download: one POST, then either a wait or the model, then one GET and
     one PATCH.

An empty pass is three list GETs against a single endpoint. Three empty passes in a row arm sleep.

## Local gates that decide whether a call happens at all

These are not part of the HTTP contract, but they govern call volume, and a partner reading the
server's access log will see their effect.

| Gate | Value |
| --- | --- |
| Article age | `ARTICLE_MAX_AGE_DAYS`, 3 by default. Older rows are dropped at the list stage. A row with no date is kept. |
| Summary checker failure | 120 seconds before that article is tried again |
| Any other failure | 120 seconds, then 1 hour from the third strike |
| Final source refusal | 6 hours, and no further call until **Retry this** |
| `202` pending | Held for the wait the server asked for |
| Summary already stored | No write at all |
| Paused or stopped on the local page | No list call, models unloaded |

A refusal is treated as final when `source_text_error` contains any of: `publisher login wall`,
`publisher paywall`, `publisher refused`, `proprietary`, `robots.txt`, `rate limited (denied)`.
Herald Fox does not currently emit the last one.

## Writing a summary publishes it

A summary written through the partner API is stored with `summary_source: partner` and becomes
visible on the public channel page at `https://{channel}.heraldfox.com/{es/}article/{id}`. The desk
front page ranks articles that have a summary ahead of those without one, then pins, then freshness
score, so a new summary can move an article onto it. Add the key only
when publishing from this computer is what you want.

The summary itself is 2–3 sentences, 80–1600 characters, in the article's own language, facts from
the source only, checked locally before it is sent. Those limits are looser than the checker Herald
Fox runs on its built-in summaries (25-word opener, 520 characters) and tighter than the partner API's
4,000-character storage limit. A summary that passes here is accepted by the PATCH.

## Known limits

The list is ordered by `updated_at`, oldest first, and Article brief reads at most 40 pages of 100
per walk before applying its 3-day age filter. It sends no `published_from`. Once more than 4,000
older rows match a walk, newer articles can fall outside what it reads. The API already accepts
`published_from`; sending it with the age cutoff in `_list_url` avoids this. That filter also drops
rows with no `published_at`, which the client keeps today.

## Next action

Count the unsummarized published rows on production and compare with 4,000.
