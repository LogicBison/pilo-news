# Source coverage and short article summaries

Pilot more independent sources and give the external summarizer better article evidence so readers can follow short summaries to the publisher.
**Status:** Website implementation verified in isolated dev (2026-12-01).
**Needs:** a live overlap check and the baseline and pilot observation windows.

## Baseline

- **Measured from checked-in profiles.** 59 of 61 feeds are enabled across 12 desks. Of those, 38 are English and 21 are Spanish. Cybersecurity, financial, and logistics each have one enabled Spanish feed. 56 enabled feeds have an explicit or default `unknown` licence. Live availability is unknown. [Profiles](../../../apps/api/config/deployments) · [Licence default](../../../apps/api/src/news_api/provisioning/domain/profile.py#L28)
- **Confirmed from code.** Ingestion temporarily stores feed bodies. The partner API exposes the text's origin, status, and expiry and can queue a page fetch. It accepts `summary`, `summary_language`, and `expected_revision` today. The external process can find published articles without a summary independently of feed polling. [Ingestion](../../../apps/api/src/news_api/articles/application/ingest.py#L276) · [Partner API](../../../apps/api/src/news_api/articles/http/partner.py#L140)
- **Measured in synthetic fixtures.** The health query's join inflated 2 stories, 7 clicks, and 5 attempts to 4, 14, and 10. An article-level login form with a 331-character teaser still returned extracted text. The focused review suite passed 69 tests. [Review evidence](../../context/HANDOFF.md#source-and-summary-review-2026-12-01)

## Work sequence

### 1. Correct source reporting and measure the baseline

The source-health report now aggregates articles and fetch days independently. PostgreSQL coverage checks multiple articles and days, a source with no fetches, and a `304` that counts as a successful poll. Capture corrected counts for the three desks as each enters the pilot. [Source health query](../../../apps/api/src/news_api/sources/infrastructure/repo.py#L280)

### 2. Add independent Spanish-language sources

**Approved pilot scope.** Add one enabled, independently operated Spanish-language feed per pilot desk, moving each from one to two. Start with logistics, then expand to cybersecurity and financial after the first desk meets the pilot checks. Start with regulators, public institutions, trade associations, and original-reporting publishers. Submit publisher-provided feeds through `./bin/sources.sh discover --file <candidate-list> --industry <desk>`. Use freshness, topical fit, language, and overlap to shortlist candidates. Check that each feed adds original coverage and does not repeat another desk's configured feed or regularly claim its article URLs. [Discovery workflow](../../../docs/source-acquisition.md#1-discover) · [Canonical URL ownership](../../../apps/api/src/news_api/articles/infrastructure/repo.py#L43)

Apply each selected profile in dev and run `python -m news_api.cli verify-sources --industry all` in the dev API service. Confirm each new source contributes an in-scope story after scoring and deduplication during the pilot. Keep a desk open for another candidate if it has no qualifying feed. The product publishes a brief original snapshot with a direct source link. Do not gate source onboarding on separate publisher-permission records.

### 3. Make page-fetch outcomes reliable

- Check for article-level login or paywall signals before accepting visible text, embedded article data, or an alternate page. An access restriction ends the attempt and preserves the existing public paywall marker where applicable. Keep extraction failures separate from confirmed access restrictions. Test a sufficiently long teaser with a login form, a header-only login widget, and a script-rendered page with no text. [Extractor](../../../apps/api/src/news_api/articles/infrastructure/text_extract.py#L192) · [Page fetching](../../../apps/api/src/news_api/articles/infrastructure/page_fetcher.py#L186) · [Partner SPEC](../../features/partner-article-api/20261130-SPEC.md#amendment-02--login-wall-2026-11-30)
- Reuse the feed fetcher's `Retry-After` parsing for page `429` and `503` responses. Honor the publisher's delay even when it outlasts a queue retry window. Preserve robots checks, public-address validation on redirects, crawler identity, and per-host pacing. Verify with mocked responses and a controlled clock. [Feed retry handling](../../../apps/api/src/news_api/articles/infrastructure/fetcher.py#L327) · [Page retry handling](../../../apps/api/src/news_api/articles/infrastructure/page_fetcher.py#L126)

### 4. Integrate the external summarizer

- Keep provider calls and built-in generation disabled for this pilot using the existing `AI_ENABLED=false` switch. The website ingests and serves article records, extracts text when requested, and publishes summaries received through the partner API. The external process owns summary work, evidence checks, and retries. [AI switch](../../../apps/api/src/news_api/articles/infrastructure/ai_client.py#L301) · [External summarizer integration](../../docs/guides/20261201-external-summarizer-integration.md)
- Have the external process use available feed text or a factual excerpt and request page text only when needed. It keeps work pending across scans and restarts, compares source evidence before submitting, and preserves an existing summary. A weak or restricted input falls back to the headline and source link. Validate with synthetic inputs through the existing API. The current payload meets the pilot's write-back requirements. Collect outcomes and input origin from the external process's aggregate counters. [Partner write-back](../../../apps/api/src/news_api/articles/http/partner.py#L232)

## Pilot and acceptance

For each desk, measure 14 complete days before onboarding and 14 after. This is a pilot design choice, with logistics measured first. Record eligible Spanish stories, stories retained after deduplication, summary outcomes, and outbound clicks by source. Take daily snapshots of article click counters and sum the changes during each window. The counters accumulate over an article's lifetime, so totals for articles created within a window do not identify clicks made during that window. Use the existing counters and treat traffic results as directional. [Publisher click tracking](../../../docs/source-acquisition.md#4-return-traffic) · [Counter update](../../../apps/api/src/news_api/articles/infrastructure/repo.py#L368)

Capture the first snapshot at the start of the window and one at the same time each day through its end. For the first desk, run the command below on the stack being measured. The CLI emits article and source IDs, timestamps, statuses, evidence origin, summary source, and cumulative clicks. Count new stories using the first window in which they appear. Use the external worker's aggregate eligibility and skip counts for the denominator.

```bash
./bin/sources.sh snapshot --industry logistics --language es \
  > "tmp/logistics-es-$(date -u +%Y%m%dT%H%M%SZ).json"
```

For each day, compare the same article's clicks against its prior snapshot. Newly observed articles created during that day start from zero. Record missing or reset counters as collection gaps. Sum the deltas by source and retain the desk, language, and sample totals beside every rate.

Target 20 eligible Spanish stories per desk per window for editorial review. Spread the sample across the days and sources, cover each evidence type available, and include stories that ended with a headline and link only. Check facts, dates, figures, attribution, and the published source link. Review all eligible stories if fewer than 20 qualify and report the sample size. A material factual error pauses expansion. Actual story and click counts are unknown until the corrected baseline is captured.

| Measure | How to check | Proposed acceptance |
|---|---|---|
| Source coverage | Enabled Spanish feeds that fetched successfully and contributed unique, retained stories | Two contributing feeds per pilot desk |
| Usable text | Eligible stories with sufficient available input divided by eligible retained stories. Break down by feed body, excerpt, and page text using external process totals | Increase versus baseline. Record empty, blocked, deferred, and extraction failures separately |
| Summary quality | Editorial review of article facts, dates, numbers, language, and publisher attribution in a matched sample | Higher share of eligible articles with grounded summaries. Zero unsupported facts in the reviewed sample |
| Publisher benefit | Outbound clicks and number of stories receiving a click per desk and source | Report the direction and traffic volume. Keep publisher links working on both summarized and headline-only cards |
| Fetch load | Page requests, queue lag, blocked and deferred outcomes | Honor publisher pacing. Verify zero provider calls from the website stack |

Run API tests, lint, format, and type checks in the dev API container. Include mocked fetches, synthetic summary write-backs, queue retry and restart cases, and public API checks that keep source text private. Attach fixtures, measurements, and any regressions to the pilot record. Run the repository's code review gates for the website changes. Pause the pilot and fall back to headline-and-link publication on a grounding or pacing failure.

**Dev verification.** `pytest -q` returned `367 passed`. The expanded Spanish write-back contract test passed on its own. Ruff lint and format and `mypy src` passed. Validation used isolated PostgreSQL and Redis with `AI_ENABLED=false`. The scope gate passed and the blast-radius check flagged the size of the declared diff for review. [Review notes](../NEXT.md#source-coverage-pilot-review)

## Decisions recorded

1. The owner approved the three-desk pilot. The plan uses logistics first, the proposed default.
2. The external process remains responsible for article summaries. The website pilot runs with provider calls disabled. The existing partner contract covers the required result.
3. Use the shortlist below. Enable one qualifying feed per desk after checking overlap against the live portfolio.
4. Use the two-week windows and 20-story review sample described above. Baseline capture starts after the source-health correction.

## Candidate feeds

**Measured on 2026-12-01.** One read-only probe per publisher host through the dev API image used the repository feed fetcher and source-quality assessor. All four returned `ok` and grade A. These are single-fetch results. Overlap and production reachability are pending.

| Desk | Candidate | Probe and source-fit follow-up |
|---|---|---|
| Logistics | The Logistics World | First choice. Its Spanish-language coverage of Mexico and Latin American supply chains complements Diario del Transporte. The probe parsed 20 items. [RSS feed](https://thelogisticsworld.com/feed/) · [Legal notice](https://thelogisticsworld.com/aviso-legal/) · [Editorial contact](https://thelogisticsworld.com/contacto-editorial/) |
| Logistics reserve | MundoMarítimo | Latin American ports and shipping. The probe parsed 25 items, all with HTTP article links. Verify HTTPS redirects or publisher canonicals before enabling. [RSS feed](https://www.mundomaritimo.cl/rss/feed/) · [Publisher contact](https://www.mundomaritimo.cl/form/contactenos/) |
| Cybersecurity | INCIBE-CERT early warnings | Adds first-party Spanish advisories to the desk. The probe parsed 10 items.  [RSS feed](https://www.incibe.es/incibe-cert/alerta-temprana/avisos/feed) · [Publisher contact](https://www.incibe.es/incibe/contacto) |
| Financial | Banco de España news and events | Adds first-party institutional releases. The probe parsed 20 items.  [RSS feed](https://www.bde.es/wbe/es/inicio/rss/rss-noticias/) · [Legal notice](https://www.bde.es/wbe/es/pie/aviso-legal/) |

## Open questions

1. Which shortlisted feeds pass the live overlap check?
2. How many eligible stories and outbound clicks does the corrected baseline yield on each desk?

## Next action

Capture the logistics baseline on the intended deployment after verifying the corrected reporting and provider-off configuration.
