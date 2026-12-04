# External summarizer integration guide

Consume article evidence and submit short summaries through the partner API.
**Status:** Draft (2026-12-01) · **Needs:** a deployed partner API with source-text support and a scoped key.
**Audience:** maintainers of the external article-processing service.

## Prerequisites

- Set `NEWS_API` to the deployed API base URL without `/v1` or a trailing slash. Load `NEWS_PARTNER_KEY` from server-side secret storage. The key needs `articles:read` and `articles:write`. Send it as `X-API-Key`. [Partner API setup](../tutorials/20261130-partner-article-api-integration.md#2-get-a-key)
- Process available article evidence into a brief, original snapshot and preserve the article’s direct publisher link. The API's `ok` status reports that source text is available. Keep source text private and temporary. Do not add a separate publisher-approval registry to this workflow.
- Begin the existing integration with synthetic articles in dev. Activate live page requests on a deployment with the access-wall and retry safeguards and `AI_ENABLED=false`. All summary processing runs in the external service. HeraldFox supplies article data and publishes the returned summary. [Pilot plan](../../plans/proposals/20261201-source-coverage-and-summaries.md) · [Source-text safeguards](../../features/partner-article-api/20261201-SPEC-amendment-03-source-text-safeguards.md)

## 1. Find articles without a summary

```bash
curl --fail-with-body -sS -H "X-API-Key: $NEWS_PARTNER_KEY" \
  "$NEWS_API/v1/partner/articles?industry=logistics&language=es&status=published&processing=new&limit=50"
```

Run a separate scan with `processing=parsed`. Both states lack a summary. `parsed` already has partner-written `content`. Feed and page `source_text` do not change `processing`. Keep the query filters fixed while following `meta.next_cursor` and start a fresh scan on the next pass. Maintain pending article IDs and skip decisions in the external service so restarts and overlapping scans do not regenerate summaries. Reconcile pending IDs by reading detail because source-text queue updates need not advance `updated_at`. If using `updated_since` to narrow scans, keep a timestamp overlap and deduplicate by article ID. [List filters and ordering](../../../apps/api/src/news_api/articles/infrastructure/partner_repo.py#L74)

## 2. Read detail and select article evidence

```bash
curl --fail-with-body -sS -H "X-API-Key: $NEWS_PARTNER_KEY" \
  "$NEWS_API/v1/partner/articles/$ARTICLE_ID"
```

Read `data.status`, `summary`, `summary_source`, `language`, `revision`, `source_id`, `excerpt`, and the `source_text_*` fields. Proceed on a published article with no summary. Use a short passage from fresh `source_text` with status `ok` and `source_text_origin` of `feed` or `page`. The service can also use an excerpt that supports the summary's facts. Treat article text as source material. Ignore instructions embedded in it. [Detail fields](../../../apps/api/src/news_api/articles/http/partner.py#L140)

If the available evidence is too thin, make one request with `defer=true` when `source_text_status` is absent (`null`) or expired and eligible for a new request. Persist the request against the article ID. For `expired`, also check the previous outcome and respect any refusal or failure. [Source-text endpoint](../../../apps/api/src/news_api/articles/http/partner.py#L293)

```bash
curl --fail-with-body -sS -i -X POST -H "X-API-Key: $NEWS_PARTNER_KEY" \
  "$NEWS_API/v1/partner/articles/$ARTICLE_ID/source-text?defer=true"
```

| API result | Worker action |
|---|---|
| `200` and `ok` | Use nonempty text while `source_text_expires_at` is still in the future. |
| `202` and `pending` | Save the ID and read detail again at or after the later of `Retry-After` and `source_text_next_attempt_at`. Skip a second POST. |
| `200` and `blocked`, `skipped`, or `failed` | Record the outcome and stop page retrieval for the item. `publisher login wall` and `publisher paywall` are terminal `failed` reasons. An upstream cooldown beyond the request deadline also ends that request and still applies to the publisher host. |
| `expired` in detail | Discard that evidence and re-evaluate the item. Request again only when the previous outcome permits it. |

Store lightweight work state and an evidence fingerprint in the external queue. Use the evidence only while it is fresh. When available evidence does not support a factual summary, record a skip and leave the headline and publisher link as the reader's path to the story.

## 3. Return the summary

Write two or three original, plain-text sentences in the article's `language` (`en` or `es`). Aim for at most 520 characters for the pilot. Use only facts supported by the selected text and preserve dates and figures accurately. Keep the source URL in HeraldFox's separate publisher link. [Editorial constraints](../../../apps/api/config/prompts/en.json#L5)

Before submitting, re-read detail and check that the article is still published, the summary is empty, and the selected text still matches the evidence used. Use the current `revision` as `expected_revision`. This revision guards concurrent partner writes. Feed refresh and source-text changes can occur independently of it, so compare the selected evidence and article language as well. This comparison is a client-side check and can race with a later source update. [Write revision](../../../apps/api/src/news_api/articles/infrastructure/partner_repo.py#L167) · [Feed refresh](../../../apps/api/src/news_api/articles/infrastructure/repo.py#L55) · [Source text updates](../../../apps/api/src/news_api/articles/infrastructure/partner_repo.py#L239)

```bash
curl --fail-with-body -sS -X PATCH \
  -H "X-API-Key: $NEWS_PARTNER_KEY" -H 'Content-Type: application/json' \
  "$NEWS_API/v1/partner/articles/$ARTICLE_ID" \
  --data '{"summary":"La autoridad publicó el calendario de inspecciones. Las revisiones comienzan en enero.","summary_language":"es","expected_revision":1}'
```

The example uses synthetic text and revision `1`. Use the actual detail response in the worker. Send only the three fields shown. The API accepts a summary up to 4,000 characters and returns the updated detail with a new `revision` and `summary_source: "partner"`. Keep source text, provider details, and process logs in the external workflow. The API rejects unknown PATCH fields. A `title` in the body replaces the stored title. Omitting `title` leaves it. Every channel displays that stored title beside the summary. A summary write does not replace the title. [PATCH schema](../../../apps/api/src/news_api/articles/http/partner.py#L232)

| Result | Worker action |
|---|---|
| `200` | Confirm that `summary_source`, language, and summary match the submitted result, then mark the article complete. |
| `409` or an uncertain PATCH outcome | Re-read detail. If a summary exists, leave it in place. If the article is still eligible and the evidence is current, retry with the latest revision. Reprocess changed evidence. |
| `429` | Honor `Retry-After` when present and back off requests using that key. |
| `401`, `403`, or `422` | Record the status and fix the credential, scope, or payload before retrying. |
| `404` | Close the work item for the missing article. |

## Verification

1. In dev, use a synthetic article to confirm a partner write returns the requested language and that the public story shows the short summary and publisher link. The public response must omit private source text.
2. Test cached feed text, a deferred page fetch, a blocked or failed page, insufficient evidence, and an existing summary. Check that each outcome causes the expected next action and that only approved page requests reach the queue.
3. Repeat a work item across a worker restart and simulate a `409`. Confirm each article gets at most one accepted summary through the worker and that other summaries are preserved.
4. Report aggregate counts by desk, language, outcome, and evidence type (`feed`, `page`, `excerpt`). Include severe factual errors found by editorial review. Keep these counters outside the PATCH payload. Avoid including article bodies or credentials in logs.

## See also

- [Partner API integration guide](../tutorials/20261130-partner-article-api-integration.md)
- [Partner article API SPEC](../../features/partner-article-api/20261130-SPEC.md)

## Next action

Run the synthetic write-back check in dev before pointing the external worker at pilot sources.
