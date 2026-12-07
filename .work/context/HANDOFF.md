# HANDOFF - session boundary

## Session status

**Closed:** 2026-12-06 - a title-only story with no full text is partial and stays on the desk as a title. A summary write is saved. Excerpt stays on the API as a reference field. Whole tree committed and pushed. No ticket ref.
**Updated:** 2026-12-06

**Uncommitted (2026-12-06):** `POST /v1/partner/articles/{id}/source-text` is removed. A partner read or summary write uses stored rows and does not fetch the publisher. Feed polling stays on the worker. Partner contract tests: 40 passed in the dev api. Not deployed.

Treat the next chat as a **new session**: do not assume unwritten goals from prior threads unless they appear in this file or linked artifacts.

**Open follow-ups (2026-12-04, awaiting owner approval):** ingest single-source regression test (`tests/integration/test_ingest.py`), SPEC R9 + OpenAPI snapshot alignment for `source_id`, and the pre-existing partner-key e2e failure (fix the assertion at `apps/web/e2e/admin.spec.ts:209` or revoke stale dev keys). All three sit outside the declared touch-scope.
**Owner decision (2026-12-04):** keep the byline. "Original article by" / "Artículo original de" stays on `articles.publisher`. No copy change.

**Spanish cybersecurity (2026-12-05)**
- Empty desk cause: Una al Día last post 2026-10-23, past the 30-day window.
- Enabled, grade A: Segu-Info, Elhacker.net, Kaspersky, Security Artwork. Security Artwork kept 0 stories. Left unenabled: WeLiveSecurity, MuySeguridad, Hackplayers, Noticias Seguridad, Cybersecurity News. INCIBE still times out at the 12s limit.
- Admin Refresh: pick a channel, then all sources or one. Sources tab: Fetch now on that row. Dev proof: Kaspersky run `6490a8eb` polled 1 feed, status ok.

**Repository state:** partial/saved coverage committed and pushed this close. No task registry, no `.work/active-ref`. Production needs a pull and rebuild to pick this up. Dev stack was used for tests.

**Recommended pick-up:** `.work/plans/NEXT.md` — deploy this commit on the production host.

**This cycle (2026-12-06, later)**
- A partner summary write sets coverage to `saved`.
- A partner title write sets coverage to `partial` only when the story has no stored full text (no partner content, and no fresh source text).
- A title correction of a story that already has text does not change coverage.
- `partial` stays `published` and is not `processing=new`, so the summarizer is not handed it again.
- The public API still returns `excerpt`. Cards, the hero, the article page, and the feed do not show that excerpt for a partial story.
- api `pytest -q`: 380 passed. ruff and mypy clean.

**This cycle (2026-12-06)**
- Fetch frequency on each desk is the wait: deployment default (12 hours) or that desk's custom hours.
- Desks already due start in groups (`ai_desks_per_tick`). The pause before the next group is `ai_rotation_minutes`, shortened to the shortest waiting frequency. One due desk is not held for that pause.
- Sources on different hosts are fetched one after another in one batch. A second source on the same host waits up to 2 minutes, then is fetched. Summaries stay in the other app.
- api `pytest -q`: 373 passed. ruff, format, and mypy clean. Message catalogs: 649 keys. Not deployed.

**This cycle (2026-12-03)**
- Twelve channels, from `docs/channel-inventory.md`.
- digital-technology keeps a story only on a subject-keyword hit. Xataka and Hipertextual are general, so Spanish stays thin beside the English specialist feeds.
- Shortlist, fetched 2026-12-03, overlap unmeasured: Data Center Market `https://www.datacentermarket.es/feed/` (2/10), DCD Español `https://www.datacenterdynamics.com/es/rss/` (2/20), MuyComputerPRO `https://www.muycomputerpro.com/feed` (2/10).
- The live keyword `centro de datos` misses the headline `centros de datos`.

**Closed:** 2026-12-02 - investigated unexplained DeepSeek spend, patched the web server, restored the partner client. No ticket ref.

**Incident summary (2026-12-02)**
- Provider billed over USD 20 on the system-news key; the app ledger on prd showed 0 requests. Owner revoked the key.
- Likely cause: React2Shell on `web` (`next` 15.1.8) while `web` held all of `.env.prd`. Log entries point to exploitation; attacker commands were not seen, so it is unproven.
- Fix committed and pushed earlier in `46fffbd`: `next` 15.5.29, no `env_file` on `web`.
- The client's 401 came from the `SECRET_KEY` rotation, which invalidates partner keys (`apps/api/src/news_api/platform/security.py:30`). Owner issued a new key and reports the client works.
- Partner flow builds no AI client: `tests/contract/test_partner_ai_free.py`; api `pytest -q` 369 passed.

**Open owner actions**
- Confirm on prd: web `next` 15.5.29 with no secret variables; api `AI_API_KEY` empty.
- Confirm database, Redis and SMTP passwords were changed; review the admin audit log; keep `/root/ir`.
- Measure the unsummarized backlog against the client's 4,000-row read limit; `pilo.local.ai` fix not approved yet.
- Plan Next 16; Next 15 security releases end 2027-01-31.

**Previous close:** 2026-12-01 - prioritized partner-summarized articles in the homepage bundle.

**Homepage summary priority (2026-12-01)** The homepage bundle previously sorted pinned stories first, then by freshness-weighted score. It ignored whether the article had a completed summary, so a high-score unsummarized article could outrank a summarized one. The bundle now ranks nonempty summaries first, then pins within each group, then freshness score. Partner `summary` write-back is the existing completion signal. A contract regression covers the worker-written summary, a pinned unsummarized story, and opposing score values. Focused regression: 1 passed. Full API verification: `pytest -q` 368 passed, Ruff check passed, `ruff format --check .` passed (191 files), and `mypy src` passed (135 files). Touch-scope passed. Blast-radius check warned `risk: medium`; MOD-06 output is recorded in NEXT.md. Not deployed.

**Source and summary review (2026-12-01)**

- The 12 checked-in deployment profiles declare 59 enabled feeds out of 61. Of those, 38 are English and 21 Spanish. Cybersecurity, financial, and logistics each have one enabled Spanish feed. The profiles record 56 enabled sources as `unknown` by value or default. Start with one independent Spanish-language publisher feed per thin desk. Use `sources discover` for freshness and overlap. The product publishes a brief original snapshot with a direct publisher link; no separate publisher-approval registry is part of this workflow (`docs/source-acquisition.md:7`, `apps/api/src/news_api/sources/application/discover.py:232`).
- Repair the health report before using it to rank or retire sources. `source_health` joins articles and daily fetch stats before aggregating, multiplying both sets of counts. Aggregate them by source first. A synthetic join with two articles and two daily rows returned 4 stories, 14 clicks, and 10 attempts against expected totals of 2, 7, and 5 (`apps/api/src/news_api/sources/infrastructure/repo.py:280`).
- Built-in summaries receive at most 280 characters of excerpt and repeat the title when it is empty. Ingestion already stores feed bodies temporarily. Page text is available through the separate partner queue. Use a bounded passage from permitted feed content first, then permitted queued page text when the feed evidence is thin. Keep the publisher link and skip the summary if the available text cannot support it. Select pending summary work independently of feed responses so a `304` or a depleted run budget does not strand it (`apps/api/src/news_api/articles/application/ingest.py:217`, `apps/api/src/news_api/articles/application/ingest.py:276`, `apps/api/src/news_api/articles/infrastructure/ai_client.py:592`, `apps/api/src/news_api/articles/http/partner.py:293`).
- Before expanding page fetching, check for article-level login and paywall signals ahead of extraction and stop on an access restriction. A synthetic login page with a 331-character preview returned that preview as successful text. The page fetch path also uses 300 seconds for a publisher `429` or `503` and omits the `Retry-After` header that feed fetching already honors. Track text yield and failure reasons by source, then compare unique retained stories, grounded summaries, and outbound clicks during a small pilot (`apps/api/src/news_api/articles/infrastructure/text_extract.py:207`, `apps/api/src/news_api/articles/infrastructure/page_fetcher.py:126`, `apps/api/src/news_api/articles/infrastructure/fetcher.py:328`).
- Verification used `jq` on the deployment profiles and the dev API Compose image for focused portfolio, discovery, source quality, normalization, summary validation, extraction, and licence tests. `69 passed in 0.85s`. Live feed availability, production coverage, end-to-end summary quality, and pilot impact are unmeasured.

**Pilot decision (2026-12-01)** The owner approved the three-desk scope. Start with logistics. The separate article-processing service owns summaries and the website pilot keeps provider calls disabled. The existing partner PATCH covers the write-back. [Updated plan](../plans/proposals/20261201-source-coverage-and-summaries.md) · [Technical guide for the external summarizer](../docs/guides/20261201-external-summarizer-integration.md)

The mocked API smoke check in the dev Compose service returned detail `200`, deferred source text `202`, summary PATCH `200`, and unknown field `422`. Live integration is unverified.

**Pilot recommendations (2026-12-01)** The Logistics World first, MundoMarítimo as reserve, then INCIBE-CERT and Banco de España on their desks. All four RSS candidates returned grade A in a single dev probe. Live overlap still needs checking. Use 14-day baseline and pilot windows with up to 20 eligible story reviews per desk per window. [Candidate feeds and measurement plan](../plans/proposals/20261201-source-coverage-and-summaries.md#candidate-feeds)

**Pilot implementation (2026-12-01)** Source health aggregates articles and fetch days independently. `sources snapshot --industry logistics --language es` exports read-only article counters for baseline and pilot deltas. Page extraction stops at confirmed login or paywall signals and the public card retains its paywall marker. Page `429` and `503` respect `Retry-After` even beyond the queue's deadline. The external service still uses the existing partner summary contract. Feed activation awaits live overlap review. Release and observation windows are pending. [Safeguards SPEC](../features/partner-article-api/20261201-SPEC-amendment-03-source-text-safeguards.md) · [Pilot next action](../plans/NEXT.md#recommended-next)

**Owner clarification (2026-12-01)** The operator confirms the site does not republish article text; it displays a short original snapshot that directs readers to the originating article. Do not make separate publisher-permission checks a source-onboarding gate. Keep fetch safeguards (robots, access-wall detection, redirect validation, and host pacing), source quality, live overlap, attribution, and direct-link checks.

**Verification** Isolated dev Compose with PostgreSQL and Redis on temporary storage and `AI_ENABLED=false`. `pytest -q` returned `367 passed in 84.39s`. The updated Spanish write-back, public output and outbound redirect test returned `1 passed in 1.25s`. Ruff, format, mypy, touch-scope, and the MOD-06 output check passed. Blast-radius check returned `risk: high` on the declared diff and flagged it for review.

**Closed:** 2026-11-30 - source-text requests queue behind host pacing, feed text is kept, and a theme class no longer looks like a paywall. Whole tree committed and pushed. No ticket ref. Not deployed.
**Updated:** 2026-11-30
**Repository state:** `main` includes the source-text queue (migrations 026 and 027) and the extractor fix. Not deployed. No task registry, no `.work/active-ref`.
**Recommended pick-up:** `.work/plans/NEXT.md` — deploy this commit with the fail-closed AI switch.

**Update 2026-11-30 (false paywall):** `menu-ani-1` on `<body>` and `is-highlight-shares` matched the noise list as substrings, so the Suardíaz page extracted 0 characters and the fetcher stored "paywall or script-rendered". Noise is now a whole class token, and `html`/`body` are never skipped. Re-fetch of that page: 3628 characters, 21 paragraphs, no failure. api ruff, format, and mypy clean; **359 passed**. Owner waived touch-scope and blast-radius. MOD-06 not written. Committed this close. Not deployed.

**Update 2026-11-30 (login wall):** a login form inside the article is now `failed` / `publisher login wall` (SPEC R21). Public cards expose `paywalled`, and HeraldFox shows "Paywalled" / "De pago" by the title (R22). Proven on the Diario Médico page for `005e3b97-3a48-5c3a-bfab-5ea4efd57c3b`: `text_chars 0`, `failure publisher login wall`. api tests for the extractor and the public card passed; web `tsc` and message check passed (646 keys). The label shows only after a source-text fetch stores that error. That article is not in the local database. Touch-scope and blast-radius were not run.

**Update 2026-11-30 (ranking):** home feed, paged list, splash and related now rank by `score * 0.5^(hours since fetched_at / 72)` as of one instant (stored score is a snapshot; articles that left their feed kept a fresh-time score, so Nov-8 items outranked Nov-27 ones). List cursor is now v2 (carries `as_of`, unrounded score); v1 cursors are refused (400 `invalid-cursor`), clients restart paging. Feed cards and partner DTO now expose `score`, `fetched_at`, `pinned` (cards). api **346 passed**, ruff/mypy clean. Not run: touch-scope/blast-radius, MOD-06; not deployed; prd scores not inspected (cause inferred from code).

**Update 2026-11-30 (script-rendered fallbacks):** extractor now reads JSON-LD/`__NEXT_DATA__` `articleBody` and the AMP twin when the HTML has no text (SPEC R20); api suite and ruff/mypy green; uncommitted. No headless browser.

**Update 2026-11-30 (text fetch):** on-request temporary source text built, uncommitted: migration `025`, `page_fetcher.py`, `text_extract.py` (stdlib, no AI), `POST /v1/partner/articles/{id}/source-text` (`articles:write`), 7-day TTL (`SOURCE_TEXT_TTL_DAYS`) + hourly purge in the worker. robots + pacing + SSRF guard reused; proprietary sources skipped; no VPN/proxy anywhere (owner asked). Gates: api **338 passed**, ruff/format/mypy clean, migration re-run 0; live dev fetch of a real FreightWaves page returned text. Not run: touch-scope/blast-radius, MOD-06. Heuristic extractor only (trafilatura needs protected `pyproject.toml`). Smoke key from earlier still in dev DB.

**Update 2026-11-30 (later):** admin UI now issues scoped keys - API keys tab has rate limit, scope checkboxes, scopes + revoked state in the list, and a connect snippet (`AdminConsole.tsx`, 9 message keys EN=ES). Gates: `pnpm run check` (645 keys), lint, tsc clean; new e2e "partner key with scopes" passed in the web container (creates a key through the UI, lists via `/api/proxy` 200, no key 401). Not run: full e2e suite and axe on the keys tab. Uncommitted.

**Update 2026-11-30:** partner article API implemented, uncommitted. Migration `024`, `articles/http/partner.py`, `partner_repo.py`, key scopes (`articles:read`/`articles:write`) in admin API and CLI, 15 contract tests; api suite **321 passed**, ruff/format/mypy clean, migration re-run `applied: 0, total: 24`, live dev smoke (401 without key, counts, list, 404 write). SPEC: `.work/features/partner-article-api/20261130-SPEC.md`; guide: `.work/docs/tutorials/20261130-partner-article-api-integration.md`. Not run: touch-scope and blast-radius gates (no `.work/touch-scope` declared), MOD-06. A dev key labelled `smoke` (articles read+write) was created in the dev DB; revoke it from `/admin`. No commit, no prd deploy.

**Closed:** 2026-11-29 - partner article API was routed and not specced. Cursor co-author lines were stripped from six other repositories by a history rewrite and force-push. This repo had none. No commit was created here.

**Updated:** 2026-11-30

**Repository state:** `main` is `10f27bc`, even with origin. Uncommitted: `.work/context/HANDOFF.md`, `.work/plans/NEXT.md`, and a `.cursorrules` axioms merge left out of the session scope. No task registry, no `.work/active-ref`.

**Recommended pick-up:** `.work/plans/NEXT.md` — spec the partner article API. The production deploy of the fail-closed switch is still open. Local checkouts of the six rewritten repositories must be reset onto the new history, not merged.

## Latest action (@ai-director)
**Date:** 2026-12-04
**Request:** "verify uncomitted changes - fix any issues, gaps, errors, smells."
**Classified bucket:** code-verify → code-repair
**Routing confidence:** high
**Executed:**
1. @code-verify uncommitted → fail: eslint `set-state-in-effect` in the new refresh-sources effect; ruff format violation in `test_digital_topics_profile.py`; no MOD-06 output; refresh form could submit source + full_reset; Fetch now ignored source status; new guard branches untested.
2. @code-repair repair - from uncommitted → keyed source-list state (fixes the lint error and a stale-list race on channel switch); picking a source clears and disables full reset; Fetch now disabled unless the source is active; two contract tests added and the source pick made explicit; profile test formatted; MOD-06 recorded in NEXT.md.
3. Re-gates: api ruff/format/mypy clean, `pytest -q` 374 passed; web eslint/tsc clean, 649 keys EN=ES, 6 themes; admin e2e 7 passed + 1 flaky retry, the refresh test passed. The partner-key e2e fails on accumulated dev keys (pre-existing, untouched by this diff; DB confirmation not run — stack stopped).
**User correction:** "stop the stack, don't run the stack" — dev compose stopped (volumes kept); remaining work done without containers.
**Blockers:** scope approval pending: ingest single-source regression (`tests/integration/test_ingest.py`), SPEC R9 amendment + OpenAPI snapshot (`docs/api/openapi.v1.json`); pre-existing partner-key e2e failure needs a test fix or dev-key cleanup.
**Next recommended:** owner approves the scope expansion, then finish the ingest regression and doc alignment

## Earlier action (@ai-director)
**Date:** 2026-12-04
**Request:** "verify a received title is the displayed title beside the AI summary on every channel"
**Classified bucket:** code-verify
**Routing confidence:** med
**Executed:**
1. Read-only trace, then a fix. Public, partner, and admin reads already return `articles.title` beside `articles.summary`. Summarizing never wrote the title. The gap: after a partner title was kept, the summary call still used the new feed headline (`ingest.py`).
2. The summary call now uses the stored title. Contract covered on legal and financial. Guides corrected: a title PATCH is accepted, and a summary write does not replace the displayed title.
3. Reader-facing bylines now use `article.by`: English "Original article by: {name}", Spanish "Artículo original de: {name}". Article page, story cards, hero, and the admin article list. Checked in the browser on the legal desk, English and Spanish.
**User correction:** none. Operator added: after the changes, check `.work/docs/guides`.
**Blockers:** none for this rule. No ticket ref.
**Next recommended:** `.work/plans/NEXT.md` — Spanish feed discovery, then deploy.

## Earlier action (@ai-director)
**Date:** 2026-12-02
**Request:** "the client now gets API key is invalid; locate the leak and verify heraldfox fetches and serves articles"
**Classified bucket:** debug
**Routing confidence:** high
**Executed:**
1. Partner keys are hashed with `SECRET_KEY` (`platform/security.py:30`). Reproduced on the test DB: 200, then 401 "API key is invalid." after changing `SECRET_KEY`, then 200 with a new key. Agent error: the rotation steps did not say this, and an earlier check wrongly treated partner keys as independent.
2. Public GETs on prd: health ok (db, redis, migrations), 12 channels serving articles, several fetched 2026-12-02; partner list without a key returns 401.
**Not verified:** which key the owner revoked; client round trip on prd with a new key.
**Next recommended:** owner issues a new partner key and updates the client endpoint

## Earlier action (@ai-director)
**Date:** 2026-12-02
**Request:** "determine whether the local-ai client calling the partner API is the leak; fix it; verify the integration guide; keep article fetching and the client working without AI in this repo"
**Classified bucket:** code-verify + docs
**Routing confidence:** high
**Executed:**
1. Partner flow import closure (26 modules): `ai_client` unreachable. Real client code against a live API on the test DB, AI off and on: three summaries written, 0 provider hits; positive control 1 hit.
2. Added `tests/contract/test_partner_ai_free.py`. api `pytest -q` 369 passed, ruff, format, mypy clean.
3. Corrected the client guide; recorded a latent list-paging limit (40 pages, oldest first). Client repo not edited.
**Verdict:** the partner API is not the leak. The likely path remains React2Shell on `web` (fixed in `46fffbd`).
**Not run:** client against a real model, production counts, client machine config.
**User correction:** none
**Blockers:** production deploy state of `46fffbd` not confirmed in this session
**Next recommended:** owner confirms prd version and measures the backlog

## Earlier action (@ai-director)
**Date:** 2026-12-02
**Request:** "find the change deployed in the last 36 hours that caused DeepSeek calls despite AI_ENABLED=false (> USD 20); analyze the partner article API for unauthorized models"
**Classified bucket:** code-verify (read-only investigation)
**Routing confidence:** high
**Executed:**
1. Static trace and diff `5315ac9..2e89a30` → one provider sender (`ai_client.py:451`), gated by `AI_ENABLED`; no new model call found. Partner routes call no model. Local client `pilo.local.ai` defaults to local vLLM (Qwen3.5-9B, GLM-OCR); its live config was not found on this account.
2. VS Code local history of `.env.prd`, hashes only → key `06f3b0b1` entered the local file 2026-11-26 03:15, saved again 2026-11-30 19:43 (O25 asked for host-only).
**Not run:** tests, prd inspection, new provider billing export.
**User correction:** none
**Blockers:** attribution needs the per-key billing export and prd checks; whether prd holds `06f3b0b1` is unknown
**Next recommended:** owner revokes the key, then sends the export and prd output
**Prd evidence (owner-run, 2026-12-02):** HEAD `2e89a30`, api/web/worker up 20 h; worker `AI_ENABLED=false`, `AI_MODEL=deepseek-flash`; prd key hash `06f3b0b1`, same as the local `.env.prd` copy; `ai_usage` 202612 and 20261202 at 0 requests, no rows for 11-17 to 12-01; `platform_settings` empty. The `ai.call` log count was not in the paste. Revocation not confirmed.
**Billing export (owner, `tmp/cost-december-02/`, daily CST buckets 11-28 to 12-02):** all system-news spend is on `sk-06dd…de4e` (fingerprint `06f3b0b1`), which the owner revoked 2026-12-02. 12-02: flash 3,562 requests, ~68.8k input and ~2.8k output tokens each, USD 20.51; `deepseek-v4-pro` 84 requests, USD 2.50. Tiny requests (about 6-14 input tokens) on that key from 11-28, before the 12-01 deploy, and one v4-pro 84-in/8-out request on 12-01. The app's prompts and model setting do not match this. Inference: another client held the key. Owner declined a search for copies; do not run one.
**Likely leak (2026-12-02, code audit):** `apps/web/package.json` pins `next` 15.1.8, inside the React2Shell unauthenticated RCE range (CVE-2025-55182; https://nextjs.org/blog/CVE-2025-66478), and `docker-compose.prd.yml` gives `web` the whole `.env.prd`, including `AI_API_KEY`, though `apps/web/src` never reads it. Exploitation is unverified: prd web logs, `docker diff`, and running version not yet seen. Proposed, awaiting owner approval (protected files): upgrade `next`, replace the web `env_file` with the variables it reads. All secrets in `.env.prd` should be treated as exposed.
**Prd evidence (owner-run, 2026-12-02):** web runs `next` 15.1.8; the web log has repeated `⨯ [Error: NEXT_REDIRECT]` entries, although `apps/web/src` never calls `redirect()`. Inference: React2Shell exploitation. Digest contents, `/tmp`, and non-cache filesystem changes not yet seen. Asked owner to preserve evidence and stop `web`.
**Fix (owner approved, uncommitted, not deployed):** `next` 15.1.8 to 15.5.29; prd `web` lost `env_file` and receives seven non-secret settings. Dev web container: version 15.5.29, `tsc`, lint and `pnpm check` (646 keys, 5 themes) passed; production image built and 8 GET routes returned 200 against the dev API with no secret variables in the container. e2e, a11y and API tests not run. Next's official 15.x security support ends 2027-01-31; the 2026-12-15 release names 16.5.x.

## Earlier action (@ai-director)

**Date:** 2026-11-30
**Request:** "verify the uncommitted changes, and make sure all is reliable and ready for production."
**Classified bucket:** code-verify
**Routing confidence:** high
**Executed:**
1. `@code-verify uncommitted` → false paywall in `text_extract.py` (substring noise). Touch-scope and blast-radius waived by the owner in the same message.
2. Fixed the noise match (whole class token; never skip `html`/`body`) and added a regression. Live Suardíaz fetch: 3628 characters, failure none. api ruff/format/mypy clean, **359 passed**.
**User correction:** do not run touch-scope or blast-radius
**Blockers:** MOD-06 not written. Not committed. Not deployed.
**Next recommended:** `@session-control close commit`

## Cross-framework action (@x-director)

**Date:** 2026-11-29
**Request:** same as the latest action above
**Frameworks involved:** .ai
**Classified bucket(s):** engineering
**Executed:**
1. `@ai-director` with the request → confirm gate shown; close arrived before intake
**Coordination notes:** ui, biz, and social were not in the request
**Blockers:** spec not written
**Next recommended:** `@feature-spec intake` for the partner article API

**Closed:** 2026-11-26 - the ~$20 on `news-prd` did not go through this app, and the AI switch is now fail-closed. Production evidence (owner-run, read-only): worker `AI_ENABLED=false`, effective `enabled=False`, `available()=False`, no admin override ever (`platform_settings` 0 rows, `audit_events ai.%` 0 rows), running image current (`ai.call` present), 0 `ai.call` lines in a log that covers 11-24/25, `refresh_runs` `summarized=0` every day since 11-14, no `ai` article created since 11-11, ledger 0 against a 400/day request cap the bill exceeds 25x. Two fail-open spots fixed in code (admin row could turn AI on over `AI_ENABLED=false`; `ai_enabled` defaulted to `True`) plus feed credentials limited to `FEED_*`. Owner revoked the key. Owner maintains the spend came from this repo; the evidence above is what the next session should check against first.

**Record (2026-11-26):** the billing export rules this app out as the sender. 11-24 1,089 req at ~66.8k input tokens/req; 11-25 9,949 req at ~82.1k/req (95% cache hits), plus 1 `deepseek-v4-pro` request (84 in / 1 out = a key-validation ping). The app sends only `AI_MODEL=deepseek-flash` and its prompts are capped at title[:300] + excerpt[:280] (~400 planned prompt tokens), so it cannot produce either pattern even with AI enabled. Signature = an agentic coding client holding a copy of the key; same signature as the 11-14→16 `heraldfox-prd` incident. Key `sk-afe38…cb7a` entered local `.env.prd` 2026-11-16 20:55 (VS Code local history `WhQ7.prd`); local copies: `.env.prd` + that history file only; none in opencode/qwen/Claude transcripts. Unknown-publisher theme extensions (installed 11-14, 11-23) checked: no code. prd host not inspected this session (ssh blocked by sandbox). App limits cannot constrain a copied key; the only hard ceiling is the provider balance. **Prd evidence (owner-run, tmp/20261125-spent20/issue-leak.md):** HEAD `5315ac9`, containers up since 11-16 20:00, worker `AI_ENABLED=false`, key `sk-afe38…cb7a`, `platform_settings` empty, `ai_usage` 0 requests, 0 `ai.call`/`ai.denied`/`offer.draft` log lines since 11-23, key held only by the stack's own processes. `summary_source='ai'` counts grouped by `updated_at` (87 on 11-24, 113 on 11-25) are carried-over summaries: `upsert_article` bumps `updated_at` on every re-fetch (`repo.py` ON CONFLICT), and the only writer of `'ai'` is `ingest.py:308` behind `ai.available()`. **Confirmed (owner-run, 2026-11-26):** worker log retained from 2026-11-17T03:00Z and covers 11-24/25 (53 `ingest.done`, 1 `offer.build.done`); 0 `ai.call|ai.denied|ai.halted|ai.peak_skip` since 11-16; `refresh_runs` 11-14→11-26 `summarized=0`, `summary_budget=0` every day; last `ai` article created 2026-11-11. The app sent no provider request in the billed window. Open: find the off-host copy of `sk-afe38…cb7a`; revoke it. **Later 11-26:** owner revoked the key. Ruled out: prd `sources` has 0 rows with `auth_type<>'none'` (feed-credential path never sent a secret); no local system-news container/process holds the key; the key is in no other `.env` under /mnt/work/Projects; pizote/mendarion/acb logs show no DeepSeek since 11-23. **Hardening (uncommitted):** `auth_secret_ref` restricted to `FEED_*` in `provisioning/domain/profile.py` and refused in `fetcher._auth_headers` (`ingest.auth_ref_refused`), so a source can never send `AI_API_KEY`/`SECRET_KEY`; 2 tests in `tests/unit/test_fetcher.py`, 18 passed, ruff clean. **Fail-closed AI switch (uncommitted, owner: "suspect only the current code"):** full audit of every reader of `ai_enabled`, every `AIClient` use and every reference to the key/base URL across the working tree (tracked + untracked) found one sender (`ai_client._chat`) and no bypass, but two fail-open spots, now closed: (1) `ai_client.config()` let the admin `platform_settings` row turn AI **on** over `AI_ENABLED=false` - env is now the master switch (`env.ai_enabled and override`); (2) `settings.ai_enabled` defaulted to `True` - now `False`. Regression test `test_an_admin_override_cannot_enable_a_disabled_deployment`. Gates in dev api container: ruff/format/mypy clean, **306 passed**. Not deployed. Owner to run on prd: running-image check for `ai.call` + `audit_events` for `ai.settings.update`.

**Closed:** 2026-11-16 - the $18.70 on the production key is still unattributed. The app now logs each provider call it sends. That log is committed and not on production. Record: goal: attribute the ~USD 15 provider spend the owner saw since 2026-11-15 while prd AI is disabled. Evidence (read-only ssh, 2026-11-16): prd host HEAD is **`3c3b51a`** (the operator deployed the M22 repair ~11-14; O21 done, containers `Up 2 days`), running api `AI_ENABLED=false`, `ai_usage` = `day|20261116` + `month|202611` all zeros, `platform_settings` empty, **zero** `provider status|ai.denied|ai.halted|summary_attempts` log lines since the 11-14 deploy, yet 48 runs / 195 articles since 11-15 (worker alive, AI dark). Single provider call site is `ai_client.py:415`, gated by `enabled` + ledger reserve. Conclusion: the spend did **not** go through this stack's metered AI path; prime suspect is another consumer of a key on the same DeepSeek account (O19), or a billing surface outside this stack. Owner lane: per-key usage in the provider console; revoking every console key costs nothing today (prd AI off, dev stack stopped) and stops the bleed. **Follow-up (same day, owner: DeepSeek per-key view shows the $15 on the prd-only key):** leak hunt excludes our code and both machines - prd containers started 2026-11-14T17:07Z with `restarts=0` and the worker's whole-life log has **0** provider lines; `ai_usage` all zeros; the key exists on the host in exactly one file (`/srv/system-news/.env.prd`, 600 root) with no cron, no stray `news_api` process and no second copy under /srv, /root, /home; git never tracked `.env.prd` (0 key lines in history); local and host copies are the same key (sha256 prefix `c78efbc3`). Conclusion: the consumer is off both machines - key material left via handling/transport (clipboard, editor, paste into a tool or chat) or the DeepSeek account itself is compromised. Stop = revoke the key in the console (zero impact today); attribute via the console's per-request log (timestamps + tokens per request). Unverified: a workstation scan for key copies in agent transcripts/clipboard/configs was blocked by credential-exploration policy and awaits owner approval. **Exhaustive in-stack enumeration (same day, owner demand):** the only DeepSeek consumers in the repo are `articles/application/ingest.py:245` (run summaries) and `offers/application/draft.py:110` (offer/legal/cyber drafts), both through the single gated `ai_client._chat`; compose prd has no cron/beat service (postgres, redis, api, worker, web), host cron is certbot/e2scrub/staticroute only, CI pins `AI_ENABLED=false`, and `.opencode/mcp/project-mcp/mcp_server.py`, `apps/web`, `apps/api/scripts`, `bin/`, Caddyfile and nginx carry no provider client - there is no third in-stack process, so the culprit holds a key copy outside both machines. **Containment (owner, 2026-11-16):** dev and prd api keys for this application are revoked. The $15+ on the prd-only key since 2026-11-15 is still unattributed. Do not fund or re-enable AI until new keys exist and the off-machine copy is accounted for. Task ref: none (owner, 2026-11-16). No `.github/task-registry.json`, and `.work/active-ref` is intentionally absent. **Recheck (2026-11-16, owner: the spend did go through this app):** live worker `get_settings().ai_enabled` is `False` with the key set; the image's only `chat/completions` post is `AIClient._chat`, and it raises before the request when that flag is false. `ai_usage` `day|20261116` and `month|202611` are 0 requests. `refresh_runs` 11-14 through 11-16 are 24 runs/day and 0 `summary_attempts`. The prd key hash appears only in `/srv/system-news/.env.prd` and the api/worker/web env. No bypass found, no code change. **Provider export (owner files, daily CST buckets 2026-11-14→16):** key name `heraldfox-prd`, total **$18.70**. flash requests 8 / 756 / 8,471 and v4-pro 0 / 1 / 154. Nov 15 flash averaged ~409k input tokens/request; Nov 16 flash ~92k and v4-pro ~464k, mostly cache hits, both peak and off-peak prices. This deploy sends only `deepseek-flash`, short prompts, `AI_OFFPEAK_ONLY=true`, and booked 0 requests. The billed key's prefix and suffix match the live `AI_API_KEY` (len 35). On the host, the only processes holding it are postgres, uvicorn, the worker, and next-server, all started 2026-11-14T17:07Z with restarts=0. None of their trees contain `deepseek-v4-pro`. **Nov 16 hourly chart (CST, $16.43, 8,625 requests):** flash peaked near 07:00 (~1,700 requests in that hour) and ran ~02:00–17:00; v4-pro is a separate burst ~14:00–16:00 (154 requests, 71.6M tokens). Production `refresh_runs` in that CST day are 16 single runs, all `summary_attempts=0`, and there is no run at 07:00 or 15:00. The sender is still not identified. **Call log (committed, not on prd):** `ai.call` is written from `AIClient._chat` for every request that is sent (model, status, elapsed_ms, message count, prompt chars, max_tokens, token counts). The key, the prompt, and the reply are omitted. A disabled client writes no `ai.call`. Tests: the 401 case logs one line, the disabled case logs none.

**Closed:** 2026-11-14 (later session) - M22 **verified and repaired**; `@code-verify milestone - M22` returned **fail**, `@code-repair repair - from milestone` cleared the code lane and re-verified **pass with gaps**. What the verify found: the admin e2e asserted a monthly ceiling of `"1"` while `.env.dev:69` carries `3`, so the AI-tab test (axe scan included) was not reproducible — and it hid because every test in `admin.spec.ts` calls `test.skip(!password)`; `ops/prometheus/alerts.yml` `AiBudgetBurn` was thresholded at `0.5 * 20`, the pre-M21 monthly default, so it could never fire against caps of $0.25/day and $3/month; no rule covered a cap bind or a halt (ingestion SPEC R19 requires an alert); `ai_denied_total` / `ai_limit_remaining` are emitted only in the **worker**, which exposes no `/metrics` (proved: 4 × `ai.denied` in the worker log, neither series on the api's `/metrics`); and the M3 money-path review was still missing. **New defect found and fixed (gap 9):** an indefinite `auth_401` halt did not survive a bucket rollover — `_ensure_rows` created the new day/month rows empty, so one call per period escaped to a key already known dead; worse, a denied `reserve` rolls its transaction back, so the rows never persisted and the panel would have shown "not halted" while refusing everything. `_ensure_rows` now inherits a still-active halt from the *immediately preceding* bucket and commits in its own transaction; `snapshot` materialises the period for the same reason. Consulting only the immediate predecessor keeps `resume` authoritative and an expired breaker expired. Proven failing-then-passing (`DID NOT RAISE BudgetExceeded` pre-fix; no ad-hoc DB write needed) and live: dev grew `day|20261114|0|auth_401` inherited from `day|20261113`, created by the api serving a real admin-panel read. Gates after repair: api **302 passed** (was 300), ruff/format/mypy clean; web lint/tsc/`636 keys EN=ES`/themes clean; admin e2e **8/8** with 2 flaky retries (45 s cold-compile timeouts — `playwright.config.ts` has no `webServer` and `baseURL` defaults to `:3000`, so e2e ran against `pnpm dev`, **not** the production build the M22 record cites); touch-scope RC 0; blast-radius RC 2 (3 areas, declared); MOD-06 addendum RC 0. **M3 was waived by the owner in-message 2026-11-14** — no named architect review exists for M21 or M22. Redirected rather than fixed here: ingestion SPEC **R19** still predates M21/M22 (`@feature-spec amend`); plan §19 statuses stale, `M22-T13/T14` absent, `NFR-cost` undefined, FR-2/FR-3 traces wrong (`@plan-repair master`). **prd still runs `e38dde0` and does not have the rollover fix.** Committed and pushed this session; dev left running with the worker on pre-fix code (that service has no `--reload`).

**Closed:** 2026-11-14 - M22 shipped and **deployed to prd as `e38dde0`**: six caps (tokens / requests / USD × day / month) reserved atomically in a durable Postgres ledger, auth-failure halt with operator resume, attempt-based allowances, staleness-weighted desk rotation, every cap overridable from `/admin`. Verified on dev and prd; `@code-verify milestone` deferred to the next session by the owner. Trigger: $21.40 / 6,974 requests / 601,649,337 tokens on the shared DeepSeek key for 2026-11-11→12; verification + defects D1-D10 in `.work/reports/20261113-ai-spend-verification.md`, risk summary in `.work/reports/20261113-mod06-m22-ai-limits.md`, iteration carrier in `.work/plans/NEXT.md` § "Current iteration - M22". Shipped: six caps (tokens/requests/USD × day/month) reserved atomically before every call in a **Postgres** ledger (`ai_usage`, migration 023 — survives a Redis flush, `destroy` and a dev→prd restore); 401/403/402 halt the period until `POST /v1/admin/ai/resume`; 5 consecutive provider failures open a 30-min breaker; a refused 4xx books the request but no money; per-run allowances count **attempts**; weighted-random desk rotation (2 desks / 60 min, staleness-weighted); all caps overridable in `/admin` → AI spend with a usage table and halt banner. Gates: api `300 passed`, ruff/format/mypy clean; web lint/tsc/check (636 keys EN=ES)/build clean; `e2e/admin.spec.ts` 8 passed with axe; migration double-run `applied: 0, total: 23`; touch-scope strict pass, blast-radius warn (in scope), mod06 pass. **Answering the owner's migration question exposed a pre-existing start-up race**: api and worker both migrate at boot, `compose up` starts them together, and `run_migrations()` had no lock — on a fresh database the loser died with `UniqueViolationError: duplicate key ... "pg_type_typname_nsp_index"` (reproduced on a throwaway `mig_race` DB; `restart: unless-stopped` masked it as a one-cycle crash). Fixed with `pg_advisory_xact_lock(741000023)` before the ledger DDL; after the fix the same race gives `api applied=23 / worker applied=0`, and `tests/integration/test_migrations_concurrent.py` (4-way, throwaway DB) fails when the lock is removed — mutation-checked. A dev `restart api worker` then booted both cleanly (`migrations.done applied: 0 total: 23`, `/v1/health` `migrations: true`, ledger and halt intact). Also fixed: the admin peak-calendar validation called `is_peak(utcnow())`, which returns early on a non-peak day, so a bad hand-edited calendar was silently kept at weekends (this is why a test passed Friday and failed Saturday); it now parses the calendar directly. Note `023_ai_usage_ledger.sql` is checksum-frozen — any further schema change goes in `024_*.sql`. Live dev proof against the revoked key: **2 provider requests total** (was 498 in 5 minutes), ledger `requests 2, tokens 0, cost 0, halted auth_401`, ingest run `summary_budget 28 / summary_attempts 1 / ai_stopped halted:auth`. Dev is left **halted on purpose** — resume from `/admin` after a new key. **Done after owner approval (2026-11-14):** the protected env files were edited — `.env.example`, `.env.dev` and `.env.prd` all carry the ten new `AI_*` keys in one aligned layout (`env-sync verify: PASS`, 146 lines each); `AI_MONTHLY_BUDGET_USD` moved `1 → 3` per the confirmed defaults, `AI_ENABLED=true` in dev and **`false` in prd until M22 is deployed** (the old code must never meet the new key with a $3 ceiling; env and code ship together or not at all). Dev was recreated with `./bin/start.sh --env dev up`: healthy, all twelve settings verified in-container, ledger and halt intact across the recreate. **prd read-only check completed** (ssh `vmi3435240` as root via `~/.ssh/recode-prod.pem`; `iterwire_ed25519` is refused): prd is on `b7d3506`, clean tree, migrations to 022, no `ai_usage`, `platform_settings` empty, Redis `ai:spend:202611 = 0.928180204`, and **124 × `provider status 401`** in 96 h. Its run history settles the attribution question: 24 runs/day (12 desks × 2, exactly the schedule), **184 summaries on 11-11 and 0 on 11-12** (`summary_budget` 0 — the $1 cap had bound), so System News' share of the $21.40 is **$0.10–0.20, under 1%**, and ~90% of the 6,974 requests and ~99.96% of the 601.6 M tokens came from another consumer of the shared key. Details: report Addendum 2. **Pending:** `@code-verify milestone - M22` (owner deferred it to the next session), funds on the new keys, then enable AI in prd from `/admin` → AI spend. No live provider call was made anywhere: the new keys carry no funds (owner instruction) and dev stays halted on `auth_401`.

**Post-close — production deployed (2026-11-14):** prd runs **`e38dde0`** with migration **023** applied and AI **disabled** by env.
1. Host `.env.prd` backed up as `.env.prd.bak-20261114-0204` (old sha `fca88b…`, 124 lines), replaced with the reviewed local file (sha `7ba31e…`, 146 lines, 19 `AI_*` keys, mode 600).
2. `/srv/system-news` pulled `b7d3506` → `e38dde0` (fast-forward, clean tree).
3. `./bin/start.sh --env prd up` rebuilt and recreated api/worker/web; **RC 0**, api healthy.
4. **The migration lock earned its keep in production:** api and worker booted together, the worker logged `migrations.applied 023_ai_usage_ledger.sql` + `applied: 1, total: 23`, the other boots logged `applied: 0, total: 23`, and there was **no crash, no traceback, no restart loop** — the pre-M22 behaviour would have killed one of them on `pg_type_typname_nsp_index`.
5. Verified: `/v1/health` `{"db":true,"redis":true,"migrations":true}`; `ai_usage` exists with **0 rows** (clean start, owner's choice); settings resolve `enabled False · daily_tok 300000 · monthly_tok 6000000 · daily_req 400 · monthly_req 12000 · daily_usd 0.25 · monthly_usd 3.0 · items 60 · desks 2 · rotation 60 · offpeak_only True · key present · deepseek-flash`; https **200** on `/`, `/es`, `/admin`, `legal.`, `financial.`, `/v1/health`; `/v1/admin/ai` **401** (present, gated); `hosts` contract **all checks passed**; worker log since boot shows **zero** provider calls (`summary.*`, `provider status`, `ai.denied`, `ai.halted` all 0) and no runs enqueued yet (none due inside the 720-minute interval).
**Coordination notes:** the old shared key stays deleted; prd's own key is in the deployed env but unfunded, and `AI_ENABLED=false` means nothing calls the provider until the owner funds the key and flips the switch in `/admin` (or in the env). The pre-M22 Redis ledger keys (`ai:spend:202611 = 0.928180204`, `ai:held:202611 = 0`) are still on prd and still unread by any code — kept deliberately as the only record of November's accounted spend.

**Closed:** 2026-11-11 (later session) — M21 verified, completed and deployed. `@code-verify milestone` returned **pass with gaps** (277 api tests, ruff/mypy clean, web 610 keys EN=ES, MOD-06 output validated, 33/33 files in declared scope, migrations 021+022 idempotent); the money-path review (**M3**) was **waived by the owner, not performed** — no named architect review exists. prd runs **`b7d3506`** with `AI_MONTHLY_BUDGET_USD=1`, the corrected peak calendar, per-channel AI switches and the admin "AI spend" overrides. `@env-sync` state: prd key-aligned, `.env.dev` still `layout 38`.

**Closed:** 2026-11-11 — M21: the AI ceiling is a ledger, not a check, and every cost knob is an admin override. `AI_MONTHLY_BUDGET_USD` defaults to **1**; each provider call reserves its worst case at peak rates before it is sent, then settles the reported usage (cache hits priced as hits). A timeout or an unparsable 200 keeps the hold, an unreadable Redis denies the call, a provider 402 stops the month. The peak calendar was wrong in both directions — the code bought 01:00–04:00 and 06:00–08:30 UTC at double rate while blocking the cheap 10:00–16:30 — and now follows the published Mon–Fri 01:00–04:00 / 06:00–10:00 schedule, configurable. Each run may summarise `remaining × 0.8 ÷ (runs left × desks)` items, capped by `AI_MAX_ITEMS_PER_RUN`; output caps trimmed. Per-channel `ai_summaries_enabled` (migration **021**) joins `auto_fetch_enabled`, so an operator can stop fetches, stop AI, or both without disabling the desk; the console's **AI spend** tab edits the seven cost values (migration **022** `platform_settings`), which override `.env` within 5 s without a restart, validate on write, audit as `ai.settings.update`, and reset to `.env`. The API key, base URL and model stay env-only. Gates: api **277 passed**, ruff/format/mypy clean; web lint/tsc/check **610 keys** EN=ES, build RC=0; admin e2e **8/8** (1 flaky retry, contacts tab); migrations 021+022 applied then re-run 0; touch-scope pass, blast-radius warn (high, all declared); readiness honest; traceability 17/17. Pushed 2026-11-11. **Done 2026-11-11:** prd now runs `b7d3506` with `AI_MONTHLY_BUDGET_USD=1` (deploy record below); the ceiling can be raised from `/admin`; `@env-sync apply` is now dev-only (`.env.dev` `layout 38`; prd `layout 10`, comments only); monthly-reset vs lifetime ceiling unanswered.

**Post-close — production deployed (2026-11-10):** prd runs **`e322788`** and is live on https. The first `up` failed because `LOG_SLOW_REQUEST_MS=` (empty, materialised by env-sync) is not a valid int: the API could not import and the stack never started. The host was patched, and the durable guard (blank non-string setting = default) is now deployed — proved in the running container with `LOG_SLOW_REQUEST_MS=` and `METRICS_ENABLED=` empty: `slow_ms 1000 metrics True`. The worker's inherited `:8080` healthcheck is disabled. Migrations **017–020** applied (20 total), `certs --check` covers every host, `hosts` all pass, apex/channel/bot/favicon 200, `/v1/outbound` 302. DeepSeek is now off-peak only on prd (`AI_OFFPEAK_ONLY=true`, window 16:30–08:30 UTC) — verified in the running container: allowed at 18:05 UTC, blocked at a simulated 12:00 UTC. A peak-window refresh still fetches and publishes, but buys no summaries; items still in the feed are summarised by the next off-peak run. Known limit: an item that leaves the feed before an off-peak run stays summary-less until a reset or backfill pass. One nginx hiccup: the docs' old hint linked `/etc/nginx/sites-enabled/system-news` at the sites *directory*, and `include sites-enabled/*` fails on a directory (`pread ... Is a directory`). The bad symlink was removed (the correct `system-news.conf` include was already there), nginx reloaded, and the hint in `bin/start.sh` + `docs/domains.md` now writes that one-line include file instead.

**Closed:** 2026-11-10 — M15–M20 delivered and verified: brand surfaces, polite fetching, content fixes, source availability, acquisition, pipeline and quality. Gates at close: api **233 passed**, web **584 keys**, build **RC=0**, Playwright **124 passed / 0 failed / 5 skipped**, `verify-sources` **52/52**, migrations **017–020** applied. `3a2a8b2` (M19) was already on origin; M20 is in the close commit. Open owner lane: **O9** production TLS, **O15** `SMTP_FROM`, and the prd deploy itself.

**Open (2026-11-10, M20 shipped):** acquisition quality per the owner's "implement all 7": a `proprietary` source is now stored as headline + link only (no excerpt, no generated summary) at ingestion; discovery's overlap runs through Postgres `pg_trgm` with the token matcher as fallback; each source can issue an unguessable `/traffic/<token>` page showing its own 30-day items, clicks, requests and success rate; `candidates refresh` re-grades the queue without touching decisions; `sources health` adds `value_score` and retirement proposals; JSON Feed 1.x parses. 233 api tests, web build green. Uncommitted.

**Open (2026-11-10, M19 shipped):** the acquisition funnel gained its trail: `discover --save` fills a candidate queue, `candidates list/decide` records the call (never reopened by a later discovery), `source_fetch_stats` records attempts/successes/refusals/items/latency per source per day from the ingest path, `sources health` derives `success_rate_30d` and `avg_ms_30d` from it, `verify-sources` warns when a source's robots text changed since the last check, `sources export` prints OPML that `discover` reads back, and `sources report` names any desk missing a configured locale. Uncommitted.

**Open (2026-11-10, M18 shipped):** source acquisition built per the owner's "build the whole thing": `sources discover` grades a URL list or OPML (permission → quality → overlap → fit) without writing anything; `licence_type` and outreach are recorded per source and shown in admin; every outbound story link now goes through `/go/{id}` → `/v1/outbound/{id}`, which counts one click and 302s to the publisher (aggregate only, no reader identifier); `sources report`/`health` show the portfolio and return traffic. The two added primary feeds are kept (O17 answered). Uncommitted.

**Open (2026-11-10, M17 shipped):** source availability implemented per the owner's "implement all" instruction: `401`/`403` now produce `denied` with a seven-day cooldown, a `403` WAF body is classified `challenge`, robots redirects are followed and validated per hop, a permission ledger records state/hash/date/delay for every source, licensed feeds can carry credentials from the environment (never in the database), `verify-sources` gates the four-healthy-source availability floor, CISA News and SEC Press Releases were added, and `/bot` now explains allowlisting. The honest crawler UA is unchanged by design; a publisher-requested UA is a per-source header, not browser impersonation. Caddy keys were commented in all three env files at the owner's request and `env-sync verify` passes. Uncommitted.

**Open (2026-11-10, C+D verified):** the interrupted 2026-11-09 C+D session was resumed, verified and finished. Fetch safety (full plan **M16**) and the content fixes pass every gate: api **209 tests**, web lint/tsc/check **579 keys**, build **RC=0**, Playwright **124 passed / 0 failed / 5 skipped** on the production build, `hosts` all 14 invariants, `verify-sources` **50/50, 0 warnings**. Six defects were found while verifying and fixed: retail parser (bare `&`), financial below the 4-source minimum (Federal Reserve feed added), cooldown gauge not reset, admin Sources not rendering the new cooldown/last-error fields, the article-404 home link empty on channel hosts, and plan drift (NEXT said `pending`; the full plan had no M16). **Committed 2026-11-10 as `c6ce202`** (53 files: M15 brand surfaces + M16 fetch safety/content) and pushed to `origin/main`, with owner approval in the same message, after `@code-verify uncommitted` returned *pass with conditions* (blast radius high, acknowledged by the owner).

**Open:** 2026-11-09 - goal: proceed to implement all plans until all is full and complete (`@x-director`)

**Open (2026-11-09, M15 shipped):** brand surfaces implemented and verified end to end —
`@code-verify milestone - M15` verdict **pass with gaps**, `@code-implementation complete - M15`
run. Emblem/lockup/tile/favicon/icon/apple derived, masthead + footer marks wired, per-host icon
check green on dev (4 hosts), gates green (lint/tsc/check/build RC=0, **Playwright 120 passed /
0 failed / 5 skipped** on the production build, axe 0 critical/serious, CLS 0.0000 at 360/1440 px).
Full plan → **v1.7**. Next in this session: `.work/plans/20261109-next-improvement.md` Tracks **C**
(fetch safety, decision 1 answered) and **D** (content fixes D1–D5, D7–D10).
Changes are **uncommitted** — `@code-verify uncommitted` before any commit.

**Closed:** 2026-11-09 — `@x-director` plan-drift pass: M15 plans verified and corrected (full plan v1.6 gains the M15-T8 row and G1 `M15-T1..T8`; brand-assets plan header, tracked-art claim and derivation block fixed), derivation smoke-tested, MOD-06 → merge_ok. M15 implementation itself is still pending.

**Closed:** 2026-11-09 — four-request analysis, M15 planned and approved, apex responsive fix, READY TO IMPLEMENT.
Analysed the logo, the missing favicons, the fetcher's access posture and the generated content against the 2026-11-07 bundle (676 articles, 52 sources, 78 runs). Produced `.work/plans/20261109-next-improvement.md` (four tracks), `.work/features/fetch-safety/20261109-SPEC.md`, `.work.ui/plans/20261109-brand-assets.md`. Added **M15 brand surfaces** to the approved plan (v1.5, owner-approved 2026-11-09) and wrote the `## Current iteration` block. Fixed the owner-reported apex defects: the desk board kept three columns (languages dropped) and stopped clipping its last column at 1024-1440 px, and the masthead wraps under 720 px so a 390 px document no longer scrolls sideways. Verified: lobby e2e 13/13, layout 58 passed (1 flaky, green on retry), axe 29/29, lint/tsc/check/build clean.

**Closed:** 2026-11-07 — email through the pilo-mail gateway, a drilled dev→prd restore, the production stack on `169.58.4.85`, and the LogicBison credit.
Email leaves through `smtp.iterwire.com:2525` as `info@links.heraldfox.com`; a real message reached the owner's gmail with DKIM/DMARC pass. `init-env` now generates Postgres/Redis passwords, `preflight` resolves the email lane, the menu restore can apply config/media/nginx, and the bundle restored 11 channels / 676 articles / 52 sources into a clean Postgres 16. Production is up on `vmi3435240` with the data restored; HTTPS is the remaining step (the TLS template's duplicate session directives were found and fixed). Every public footer now carries the LogicBison mark and wordmark.

**Prior close — 2026-11-06:** offer generation, reviewer-gated public references, and lead/contact attribution.
Per-channel cadence and offer switches shipped; legal/cyber drafts generate automatically; public reference pages and publish/unpublish shipped; contact and lead attribution now store source/UTM/session/country with hashed network identifiers. 143 API tests, admin e2e 7/7, production build green. Remaining: email delivery, named reviewers, `GEO_COUNTRY_HEADER` edge value, and marketing-consent confirmation.

**2026-11-06 (channel automation):** the worker already fetched automatically on a
12-hour deployment default. Added a per-channel cadence that overrides it (`NULL` =
default), an automatic-fetch pause, and operator switches for the four free offers
(consultation, weekly brief, ask-one-question, gated asset). Migration 013; admin
Channels tab rewritten as a managed list with an inline editor; public pages render
only active offers. Verified: 124 API tests, 87 Playwright on a production build,
and a browser save/restore check against the dev API. SPEC:
`.work/features/channel-automation/20261106-SPEC.md`.

**Closed:** 2026-11-06 - S1 screens shipped: contact, about and admin-console implemented from approved SPECs. 80 Playwright tests pass on a production build (admin sign-in included); axe 0 critical/serious on 21 URLs; 329 catalog keys; 11/11 contrast. Every channel now publishes an RSS 2.0 feed in both locales. Along the way: the funnel proxy no longer returns a false 503 on 204, and the about page stopped claiming a seven-day window while every channel runs 30 days.

**Updated:** 2026-11-16

**Prior session (closed 2026-11-06):** eleven channels. M9 shipped config-driven asset cards and one secondary rung; M10 added the digital-technology demand test (three topics, `placement="topic"`, migration 012); M11 built the eleventh channel (`digital-technology`): its own `datacenter` skin with a CC BY-SA photo, six grade-A feeds, 26 EN + 1 ES items, and the channel inventory regenerated. 113 api tests; web checks; 64 Playwright passed / 1 skipped; 11/11 contrast.

**Prior session (closed 2026-11-05):** lead-generation offer rungs built after the UI close: ask-one-question and gated-asset leads (migration 010), funnel read-out + admin tab, UTM capture, briefs archive, topic hubs, disposable-domain rejection; plus the biz offer brief and the product-feasibility verification. 108 API tests; 57 e2e / 1 skipped on a production build; axe 0 violations on 11 URLs; build + lint + typecheck + check green.

**Prior session (closed 2026-11-05, earlier):** SPEC approvals, a11y milestone audit (+F1/F2), S0 catalog primitives, photographic bands on all ten channels. Then the earlier close: editorial-conversion v2 + ten channels + inventory/QA gates. 108 API tests; 57 e2e / 1 skipped; 40/40 layout; axe 11/11; 80 pages; 10/10 contrast. Ten SPECs in `Review`; visual verify **pass with gaps**.

## Cross-framework action (@x-director)

**Date:** 2026-11-11
**Request:** "I have updated .env.prd, can you update the .env.prd in production and refresh production's deployment?"
**Frameworks involved:** .ai
**Classified bucket(s):** engineering
**Routing confidence:** high
**Preflight (frameworks installed):** .ai yes | .ai.ui yes | .ai.biz yes | .ai.soc yes | .ai.cto yes | .ai.flutter yes | .ai.mlt yes
**Executed:**
1. Host `.env.prd` backed up as `.env.prd.bak-20261111-1805` (old sha `e4d76d…`, 118 lines), replaced with the reviewed local file (sha `fca88b…`, 124 lines, mode 600).
2. `/srv/system-news` pulled `4dd0c1a` → `b7d3506` (fast-forward, clean tree).
3. `./bin/start.sh --env prd up` rebuilt and recreated api/worker/web; **RC 0**.
4. Migrations **021 + 022** applied on start (`applied: 2, total: 22`); a second `migrate` run reports `applied: 0, total: 22`.
5. Verified: api healthy (`db/redis/migrations` all true), settings resolve `budget 1.0 · items 60 · offpeak_only True · windows 01:00-04:00,06:00-10:00 · days 1-5 · pacing shadow · bot HeraldFoxBot`; https 200 on `/`, `/es`, `/admin`, `legal.`, `financial.`; `hosts` contract all pass; `/v1/admin/ai` returns 401 (present and gated).
**User correction:** none
**Coordination notes:** the deployed env drops `AI_OFFPEAK_START`/`AI_OFFPEAK_END` (dead keys at both commits) and gains `AI_PEAK_WINDOWS`/`AI_PEAK_DAYS`/`AI_PEAK_HOLIDAYS`; the M21 empty-env guard shipped in the same commit, so blank non-string keys are safe at startup.
**Blockers:** none
**Next recommended:** `@code-verify milestone - M21`; raise the ceiling from admin → AI spend if `1` is not the live intent.

---

## Fresh start - what the next session should do first

1. Run **`@session-control start`**.
2. Read `.cursorrules`, this file, `.work/plans/NEXT.md`.
3. ~~**Implement M15**~~ done 2026-11-09. ~~**Track C+D**~~ **done and verified 2026-11-10**
   (full plan **M16**): no plan work is open. Next is the owner lane — **O9** production TLS
   (`./bin/start.sh --env prd domains --write`, `nginx -t`, reload, `certs --check`, `hosts`),
   then the D-trial read of the next natural refresh.
4. **Apex:** the lobby lives in `apps/web/src/components/lobby/`; its copy is
   `.work.biz/strategy/20261107-lobby-copy.md` (140 keys, EN/ES). Change copy there
   first, then in `apps/web/src/messages/`.
5. After any channel add/remove: `./bin/channels.sh --write` and commit the inventory.
6. Re-run `python -m news_api.cli verify-sources --industry all` after any portfolio
   change; it must exit 0.
7. Still pending from M8: k6 (`tests/perf/k6-smoke.js`), remote CI, CATALOG init.
8. For launch: answer U1 brand, U9 analytics, U10 traffic, then run
   `.work/plans/operations/20261105-launch.md`.
9. **Deploy the footer credit:** `git pull` on the host, `./bin/start.sh --env prd up`,
   then check the channel, lobby and admin footers on the live hosts.

### Conditional reads

| If the task touches… | Read first |
|----------------------|------------|
| Any code or new feature | `.work/standards/20261105-CONVENTIONS.md`, `20261105-DIRECTORY_MAP.md` |
| Public API | `.work/standards/20261105-api-style-guide.md`, `docs/api/README.md` |
| Adding an industry | `docs/adding-an-industry.md` |
| Ingestion/AI | `.work/features/ingestion-pipeline/20261105-SPEC.md`, `apps/api/config/` |
| Web/UI | `.work/features/industry-sites/20261105-SPEC.md`, `apps/web/src/` |
| Backups/restore | `.work/plans/operations/20261105-backup-restore.md` |
| Security | `.work/standards/20261105-threat-model.md`, `20261105-data-classification.md` |
| Any prose/chat | `.work/voice/README.md` |

---

## Gate snapshot

| Phase | Status | Evidence |
|-------|--------|----------|
| P0-P6 foundation | done | docs 01-04, ADRs 001-013, SPECs, standards |
| M1 scaffold | done | compose dev/prd, Dockerfiles, `bin/start.sh` |
| M2 schema/channels | done | migrations 001-003 run twice; 5 channels |
| M3 ingestion | done | fixture tests + live feeds + worker scheduler + refresh runs |
| M4 AI summaries | done | DeepSeek `deepseek-flash`; 19 legal summaries stored; fail-open tested |
| M5 public API | done | contract tests, ETag/304, bundle/fallback, rate limits, leads |
| M6 sites | done | lint/type/build, Playwright public + axe, EN/ES routes |
| M7 console | done | auth/CSRF contract tests, sources/pins/keys/audit/leads |
| M8 hardening | done (prd deploy pending) | metrics/alerts/dashboards, runbooks, security review, backup drill |
| Any-industry template | done | create-channel endpoint + web + docs + tests |
| Isolation | done | random host ports; `*-net`/`*-data`; DB/Redis internal |
| Backups | done | volume archive + 2026-11-05 drill; pg_dump bundle drill 2026-11-07 |
| CI | written, not run on GitHub | `.github/workflows/ci.yml` |
| k6 / Lighthouse CI | scripts written, not run in prd | `tests/perf/k6-smoke.js` |
| prd deploy | **live on `e38dde0`**, migrations 001–023 applied, TLS covers every host, AI disabled by env | verified 2026-11-14 |
| deployment profile | done | `apply-profile` CLI, `config/deployments/*.json` (6), `docs/deployment-profile.md`; ports/adapters seam |
| source quality | done | `verify-sources` CLI, 26/26 feeds grade A, 0 coverage warnings, ADR 014, `docs/source-quality.md` |
| custom industry proof | done | `cybersecurity` and `stem-cell` created from profiles only, serving content |
| stem-cell channel | done | `config/deployments/stem-cell.json`: 6 feeds (4 EN + 2 ES), 5 topics, 53 articles after first refresh |
| instant industry switch | done | `./bin/start.sh industry financial` -> `/` redirects to `/financial`, no rebuild |

| channel subdomains | done | ADR 015, `middleware.ts` + `lib/url.ts`, `start.sh hosts` 14/14 |
| host nginx edge | HTTP answers; TLS template fixed, cert/reload pending | `ops/nginx/`, `start.sh domains`/`certs`, `docs/domains.md` |
| dev→prd migration | done and drilled | `start.sh backup`/`restore`; restored into fresh postgres and into the prd stack |
| apex site | done | ADR 016, lobby + services + legal pages, `GET /v1/desks`, `e2e/lobby.spec.ts` |
| channel inventory | gated | environment-free block, live/profile fallback, CI check |
| request logging | outcome-based | probes silent, 0 lines per 30 s idle |
| fetch safety (M16) | done | politeness 18 tests, fetcher outcome tests, `verify-sources` 50/50, `hosts` 14/14, bots page live in EN/ES |
| source availability (M17) | done | permission ledger, denied/challenge outcomes, licensed-feed auth, availability gate 52/52, `/bot` allowlist block |
| source acquisition (M18) | done | discovery + overlap, licence/outreach register, outbound click counting, portfolio health |
| acquisition pipeline (M19) | done | candidate queue, per-source fetch history, robots-change warning, OPML round-trip, language gaps |
| acquisition quality (M20) | done | licence enforcement, pg_trgm overlap, traffic page, queue refresh, value/retirement, JSON Feed |
| AI spend cap (M21) | done, deployed `b7d3506` | reserve/settle Redis ledger, `$1` ceiling, peak calendar, per-channel switches, admin overrides |
| reliable AI limits (M22) | done, deployed `e38dde0`; **verified + repaired 2026-11-14, repair not yet on prd** | Postgres `ai_usage` ledger, 6 caps (tokens/requests/USD × day/month), auth halt + breaker + resume, attempt-based allowance, desk rotation, migration advisory lock; halt now survives a bucket rollover, e2e reads caps from env, `AiHalted`/`AiCapReached` rules added |

**Integrity:** no known waivers except the money-path review. Dev stack running (`system-news-dev`, halted on `auth_401` by design; the worker process still holds pre-repair code — that service has no `--reload`). prd running `e38dde0` with AI disabled pending key funds, so it lacks the rollover fix. `@code-verify milestone - M22` ran 2026-11-14: **fail → repaired → pass with gaps**. The M3 money-path review was **waived again by the owner** on 2026-11-14 — no named architect review exists for M21 or M22. U36: the AI alert rules are inert (worker has no `/metrics` exporter, compose deploys no Prometheus).

---

## Verification evidence (this session)

| Gate | Command | Result |
|---|---|---|
| **M22 verify + repair (2026-11-14, later session)** | `@code-verify milestone - M22` → `@code-repair repair - from milestone` | verify **fail** (admin e2e asserted `"1"` vs `.env.dev:69` `3`; `AiBudgetBurn` thresholded at the pre-M21 cap of 20; no cap/halt alert; AI metrics unscrapeable; M3 review missing) → repair → **pass with gaps**; new defect found and fixed: an indefinite halt did not survive a bucket rollover |
| api gates after repair (2026-11-14) | `ruff check .` · `ruff format --check .` · `mypy src` · `pytest -q` in the dev api | clean · 182 files formatted · no issues in 130 files · **302 passed** (300 before the two new ledger tests) |
| web gates after repair (2026-11-14) | `pnpm lint` · `tsc --noEmit` · `pnpm check` · admin e2e with `E2E_ADMIN_PASSWORD` | ✔ no ESLint warnings or errors · clean · **636 keys EN=ES**, themes ok 5 channels · **8/8** (`2 flaky, 6 passed`), AI-cap test ✓ 3.9 s incl. axe. `pnpm build` not re-run — no `apps/web/src/` change. e2e ran against `pnpm dev` (`playwright.config.ts` has no `webServer`, `baseURL` → `:3000`), which is where the two 45 s cold-compile retries came from — **not** the production build the M22 row above cites |
| Halt rollover fix (2026-11-14) | `pytest tests/integration/test_ai_budget.py -k 'rollover or new_bucket'` before and after the change, then read `ai_usage` on dev | before: `FAILED … DID NOT RAISE BudgetExceeded`. after: `29 passed`. live: `day\|20261114\|0\|auth_401` inherited from `day\|20261113`, `updated_at 15:35:28`, created by an admin-panel `snapshot()`. No ad-hoc DB write was needed |
| Alert rules after repair (2026-11-14) | `yaml.safe_load(ops/prometheus/alerts.yml)` | ok, **11 rules**: `AiBudgetBurn` retuned `0.5 * 20` → `0.125` (half the daily cap), new `AiCapReached` (p2) and `AiHalted` (p1) on `ai_denied_total`. Inert until U36 is answered |
| Change safety after repair (2026-11-14) | `touch-scope-verify.sh --strict` · `blast-radius-check.sh` · `mod06-output-check.sh` | pass RC 0 · warn RC 2 (`files=9 lines~=197 areas_crossed=3`, all declared) · pass RC 0 (addendum) |
| M22 api gates (2026-11-14) | `ruff check .` · `ruff format --check .` · `mypy src` · `pytest -q` in the dev api | clean · 182 files formatted · no issues in 130 files · **300 passed** (277 at M21) |
| M22 web gates (2026-11-14) | `pnpm lint` · `tsc --noEmit` · `pnpm check` · `pnpm build` | clean · clean · **636 keys EN=ES** (610 at M21), 5 channels contrast · compiled, 6/6 static |
| M22 admin e2e (2026-11-14) | `pnpm exec playwright test e2e/admin.spec.ts` | **8 passed**, incl. axe WCAG 2.1 AA on the AI tab, the daily>monthly refusal, a save round-trip and reset |
| Migration idempotency (2026-11-14) | `python -m news_api.platform.migrations` twice, dev | `applied: 0, total: 23` both runs |
| **Migration concurrency (2026-11-14)** | two processes migrating a throwaway `mig_race` database | before the lock: `[worker] IntegrityError … pg_type_typname_nsp_index`, `[api] applied=23`. after: `[api] applied=23`, `[worker] applied=0`. `tests/integration/test_migrations_concurrent.py` (4-way) **fails when the lock is removed** — mutation-checked, file restored sha-identical |
| Live cap proof, dev (2026-11-13) | one `AIClient.summarize()` pair + one full ingest run against the revoked key | **2 provider requests total** (was 498 in 5 min pre-fix); `ai.halted reason=auth_401` then `ai.denied reason=halted:auth_401`; run stats `summary_budget 28 / summary_attempts 1 / summarized 0 / ai_stopped halted:auth`, `status ok`, 80 fetched, 2 new |
| Ledger durability, dev (2026-11-14) | `./bin/start.sh --env dev up` (full recreate) then read `ai_usage` | both rows intact (`requests 2, cost 0, halted auth_401`), all 12 new settings resolve, `/v1/health` migrations true |
| Spend attribution (2026-11-14) | prd read-only over ssh: ledger, `refresh_runs`, `articles`, `platform_settings`, worker log | prd `$0.928` of `$1`, 24 runs/day, **184 summaries on 11-11 and 0 on 11-12**, 124 × 401 in 96 h → System News' share of the `$21.40` is **$0.10–0.20**, ~0.22 M of 601.6 M tokens |
| Change safety (2026-11-14) | `touch-scope-verify.sh --strict` · `blast-radius-check.sh` · `mod06-output-check.sh` · `master-plan-verify.sh` · `env-sync.sh verify` | pass · warn high, all declared · pass · 25/25 sections ok · PASS (3 files aligned, 146 lines) |
| prd deploy (2026-11-14) | `./bin/start.sh --env prd up` + the checks in the post-close record | RC 0, api healthy, 023 applied once with no race casualty, https 200 ×6, `/v1/admin/ai` 401, `hosts` all pass, zero provider calls |
| M15 code gates (2026-11-09) | `pnpm lint` · `tsc --noEmit` · `pnpm check` · `pnpm build` | ✔ · ✔ · ✔ (567 keys, 11/11 contrast) · **BUILD_RC=0** |
| Playwright (2026-11-09, production build) | `pnpm build` + `next start` in a throwaway container (`.next` on `system-news-dev_web_next_prod_v2`) | **120 passed / 0 failed / 5 skipped, exit 0** |
| axe (2026-11-09) | `e2e/accessibility.spec.ts` incl. new brand assertions | 0 critical/serious |
| Layout/CLS (2026-11-09) | measured `/`, `/es`, `/services` × 360 & 1440 px | overflow **0**, **CLS 0.0000** (6/6), emblem 28 px @360 / 32 px @1440 |
| Icons per host (2026-11-09) | curl matrix: apex EN/ES + `stem-cell.`, `financial.`, `legal.localhost` | `favicon.ico` 200 `image/x-icon` everywhere; exactly **1** `rel="icon" href="/favicon.ico"` per doc; apex vs subdomain bytes identical |
| Assets (2026-11-09) | `identify` on `src/app/*` | favicon 48/32/16 (16 px non-blank), icon 512, apple 180 **100 % opaque** (corner `srgb(11,18,32)`) |
| Routing (2026-11-09) | `./bin/start.sh hosts` | **14/14** incl. *the lobby carries the brand* (asserts HeraldFox) |
| MOD-06 + scope (2026-11-09) | `mod06-output-check.sh` · `touch-scope-verify.sh` · `traceability-verify.sh` · `blast-radius-check.sh` | pass · pass · **17/17 FR** · warn (files=21, lines≈189, areas `apps bin .work .work.ui`, all declared) |
| api notify fixture (2026-11-09) | `pytest tests/unit/test_notify.py` | 12 passed |
| Plan drift (2026-11-09) | `touch-scope-verify.sh` / `traceability-verify.sh` / `mod06-output-check.sh` / `blast-radius-check.sh` | pass · 17/17 FR · pass · medium = docs only, MOD-06 merge_ok |
| Derivation smoke test (2026-11-09) | six `convert` commands in `tmp/` (removed after) | emblem 700×700 transparent, lockup 1265×921, tile 512×512, favicon 48/32/16, icon 512, apple 180 opaque |
| Lobby e2e (2026-11-09) | `pnpm exec playwright test e2e/lobby.spec.ts` | 13 passed |
| Layout e2e (2026-11-09) | `pnpm exec playwright test e2e/layout.spec.ts` | 58 passed, 1 flaky (green on retry) |
| Accessibility (2026-11-09) | `pnpm exec playwright test e2e/accessibility.spec.ts` | 29 passed |
| Web gates (2026-11-09) | `pnpm lint`, `tsc --noEmit`, `pnpm check`, `pnpm build` | clean, 567 keys, 11/11 contrast |
| Board fit (2026-11-09) | rendered sweep 320-1440 px | 33 cells, 0 clipped, 0 page overflow |
| API (2026-11-07) | `pytest -q` in the dev api | 164 passed |
| Web (2026-11-07) | `pnpm lint`, `tsc --noEmit`, `pnpm check` | clean, 567 keys |
| Email (2026-11-07) | live send through the gateway | delivered; `dkim=pass d=links.heraldfox.com`, `dmarc=pass` |
| Restore drill (2026-11-07) | bundle replayed into a clean Postgres 16 | 11 channels / 676 articles / 52 sources / 16 migrations |
| Footer (2026-11-07) | rendered `/`, `/legal`, `/es`, `/admin` | LogicBison mark and link present |
| API (prior) | `./bin/start.sh dev test` (ruff, format, mypy, pytest) | 152 passed, no issues |
| Web | lint, `tsc --noEmit`, catalogue/theme check | clean, 566 keys in EN and ES |
| OpenAPI | `python scripts/export_openapi.py` + diff | snapshot current (`/v1/desks`, cta `surface`) |
| Inventory | `./bin/channels.sh --check` (live API and profile fallback) | ok both ways, 11 rows |
| Routing | `./bin/start.sh dev hosts` | 14/14 |
| Production image | `docker compose -f docker-compose.prd.yml build web` + serve | built, all apex routes 200, 11 plates |
| Playwright (prod) | lobby + accessibility + public + layout | 111 passed; lobby + axe alone 41 passed |
| Playwright (dev) | full suite incl. admin | 115 passed, 0 failed (3 flaky, retried green) |
| Contrast | every text node on six apex pages | 0 failures below 4.5:1 (dev and prod) |
| Links | every internal href on six apex pages | 26/26 return 200 |
| Logs | 30 s idle after the change | api 0, web 0, worker 0 lines |
| Migration | 016 applied on dev and on the restored prd copy | `applied: 0, total: 16` |
| C+D gates (2026-11-10) | api `ruff`/`format`/`mypy`/`pytest`; web `lint`/`tsc`/`check`; `pnpm build` | **209 passed** · **579 keys**, 11/11 contrast · **RC=0** |
| Playwright (2026-11-10) | full suite on the rebuilt production bundle | **124 passed / 0 failed / 5 skipped** |
| Sources (2026-11-10) | `verify-sources --industry all` | **50 sources, 50 passed, 0 warnings** |
| Hosts (2026-11-10) | `./bin/start.sh --env dev hosts` | **all checks passed** (14 invariants) |
| Parser repairs (2026-11-10) | `test_normalize.py` (bare `&`, CDATA untouched) | 2 new tests pass |
| Politeness (2026-11-10) | `test_politeness.py` (fake clock, no network) | 18 passed |
| M17 gates (2026-11-10) | api `ruff`/`format`/`mypy`/`pytest`; web `lint`/`tsc`/`check`; `pnpm build` | **218 passed** · **583 keys**, 11/11 · **RC=0** |
| M17 Playwright (2026-11-10) | full suite on the rebuilt production bundle | **124 passed / 0 failed / 5 skipped** |
| M17 sources (2026-11-10) | `verify-sources --industry all` | **52/52, unavailable 0, rc=0**; all 52 recorded `allowed` |
| M17 migration (2026-11-10) | migrations run twice | `applied: 0, total: 17` on re-run |
| M18 gates (2026-11-10) | api `ruff`/`format`/`mypy`/`pytest`; web `lint`/`tsc`/`check`; `pnpm build` | **222 passed** · **584 keys**, 11/11 · **RC=0** |
| M18 discovery (2026-11-10) | `sources discover` on three real feeds | BBC business **accept** (47 items, overlap 0.0); CISA + The Register **reject** (configured); robots + quality paths exercised |
| M18 outbound (2026-11-10) | `GET /v1/outbound/{id}` | **302** + publisher URL + `no-store`; unknown id **404**; `outbound_clicks` 0 → 1 |
| M18 health/report (2026-11-10) | `sources health --industry legal`, `sources report` | rows with `items_7d`/`items_30d`/`clicks_30d`; portfolio by desk |
| M19 gates (2026-11-10) | api `ruff`/`format`/`mypy`/`pytest` | clean · **224 passed** |
| M19 queue (2026-11-10) | discover `--save` → `candidates list` → `decide` | saved 1, decided `accepted` with note, snippet returned |
| M19 export (2026-11-10) | `sources export` → `parse_candidates` | OPML round-trip test; 52 enabled sources exported |
| M19 migration (2026-11-10) | migrations twice | `applied: 0, total: 19` on re-run |
| M20 gates (2026-11-10) | api `ruff`/`format`/`mypy`/`pytest`; web `lint`/`tsc`/`check`; `pnpm build` | **233 passed** · 584 keys · **RC=0** |
| M20 pg_trgm (2026-11-10) | `overlap_share` on a real legal title | same title **1.0**, unrelated **0.0** |
| M20 traffic (2026-11-10) | token + `GET /v1/traffic/<token>` + built page | 200; page renders `Reading record`, source name, clicks |
| M20 refresh (2026-11-10) | NIST candidate saved then refreshed | re-graded `accept`, status untouched |
| M20 health (2026-11-10) | `sources health --industry legal` | `value_score` present; no retirement proposals |
| M20 migration (2026-11-10) | migration 020 | `applied: 1` then re-run `applied: 0, total: 20` |

Not verified: production HTTPS after the duplicate-directive fix (`nginx -t`, reload, `certs --check`); the footer credit on the live hosts; R10's seeded-cooldown render (no cooldown seeded in dev — lint/tsc/build only); D1–D5 on live output (waits for the next natural refresh, decision 3); the prd shadow week for pacing.

## Open owner actions

| # | Action | Blocks | Owner | Where |
|---|--------|--------|-------|-------|
| O1 | ~~Ratify ADRs 001-013~~ approved | - | owner | `.work/decisions/` |
| O2 | ~~VPS provider/budget~~ approved | - | owner | ADR 005 |
| O3 | ~~NFR targets~~ approved | - | owner | doc 04 §5 |
| O4 | ~~Stack files~~ approved/created | - | owner | operations proposal |
| O5 | Fill remaining unknowns: U1 brand, U7 roles, U9 analytics, U10 traffic, U11 legal review, U12 sponsored (U8 closed: gateway integrated and tested) | launch | owner | `.work/plans/UNKNOWNS.md` |
| O6 | ~~Master plan~~ approved | - | owner | full plan v1.1 |
| O7 | prd domain/DNS + provider | prd deploy | owner | launch checklist |
| O8 | CDN/off-site backup bucket (optional) | RPO | owner | backup doc |
| O9 | ~~Finish production TLS~~ done 2026-11-10: https 200, `certs --check` covers every host, `hosts` all pass | - | owner | `docs/domains.md` |
| O10 | Approve the `.github/workflows/ci.yml` inventory gate before it runs on a PR | CI | owner | workflow file |
| O11 | Delete the now-unused `Caddyfile` (ADR 015 replaced the edge) | tidiness | owner | repo root |
| O12 | Decide the brand string across surfaces (D-018 covers the apex; channel footers still say System News) | consistency | owner | `.work.biz/decisions/` |
| O13 | Deploy the footer credit: `git pull` + `./bin/start.sh --env prd up` on the host | live attribution | owner | `apps/web/src/components/DevelopedBy.tsx` |
| O14 | Reconcile the host's local TLS template edit before pulling; the repo now carries the fix | clean pull | owner | `ops/nginx/site.conf.template` |
| O15 | Approve the `SMTP_FROM` spelling change to **HeraldFox** in `.env.example` / `.env.dev` / `.env.prd` (protected surfaces — needs same-message approval) | brand consistency in outgoing mail | owner | `.env.example` (`SMTP_FROM` block) |
| O16 | ~~Approve the `BOT_*`/`FETCH_*` keys in `.env.example`~~ approved 2026-11-10, keys added under "crawler identity and pacing" | - | owner | `.env.example` |
| O17 | ~~Confirm CISA News and SEC Press Releases~~ answered 2026-11-10: keep both | - | owner | `apps/api/config/deployments/` |
| O18 | Fund the new per-environment DeepSeek keys, then enable AI in prd with `AI_ENABLED=true` + recreate (since 2026-11-26 `/admin` can only turn AI off, never on over a disabled env). prd is deployed and capped but **silent** until then | AI summaries on prd | owner | `/admin` → AI spend |
| O19 | Identify what else used the retired shared key: ~600 M tokens at ~86 k per request over 11-11→12 was not this system (its worst case is ~0.22 M tokens). The key is deleted, so the consumer is now failing somewhere else | cost visibility | owner | outside this repo |
| O20 | Decide whether dev's `auth_401` halt stays (it is the safe parking spot) or is resumed once the dev key has funds | dev AI | owner | `/admin` → AI spend → Resume |
| O21 | **Deploy the 2026-11-14 repair to prd** (`git pull` + `./bin/start.sh --env prd up`): the halt-rollover fix is code, and prd still runs `e38dde0`, where an indefinite `auth_401` halt lapses for one call at every day and month boundary | prd correctness of the kill switch | owner | `/srv/system-news` |
| O22 | Answer **U36**: give the worker a `/metrics` exporter and/or deploy Prometheus. Until then `AiHalted`, `AiCapReached`, `AiBudgetBurn`, `AiFailureRate`, `StaleChannel` and the three Grafana dashboards read nothing, so a silent AI stop pages nobody | alerting on the money path (ingestion SPEC R19) | owner | `ops/prometheus/`, compose (protected) |
| O23 | Name an architect for the money-path review, or accept the risk in writing: M3 was waived at M21 and again at M22, so no independent review of the AI spend path exists | M3 gate on any future AI-cost change | owner | `.work/context/HANDOFF.md` §Session status |
| O24 | **Deploy the fail-closed AI switch** (`git pull` + `./bin/start.sh --env prd up`, which rebuilds): `AI_ENABLED=false` becomes absolute, default off, feed secrets `FEED_*` only | prd kill switch cannot be overridden | owner | `/srv/system-news` |
| O25 | Before any new DeepSeek key: create it on the host only (`/srv/system-news/.env.prd`, never the local file or an editor), keep `AI_ENABLED=false`, run the 72 h DNS watch (`tcpdump ... port 53 | grep deepseek`), fund at most $2 and compare console spend with the watch log | attribution of the recurring spend | owner | prd host |

---

## What this cycle produced

| Date | Session | Artifacts |
|------|---------|-----------|
| 2026-12-04 | **Received title and original-author byline** | `ingest.py` summarizes the stored title after a partner title is kept. Public and admin bylines use `article.by` (English "Original article by:", Spanish "Artículo original de:"). api `pytest -q` 370 passed, ruff, format, mypy clean. Web catalogs 646 keys, `tsc` clean. Browser check on the legal desk, English and Spanish. No ticket ref. Not deployed. |
| 2026-11-30 | **Source-text queue and false paywall** | migrations `026`/`027`, `source_text.py`, partner queue, feed text kept, noise match is a whole class token (`html`/`body` never skipped). Suardíaz re-fetch: 3628 characters, no failure. api **359 passed**. Owner waived touch-scope and blast-radius. MOD-06 not written. No ticket ref. Not deployed. |
| 2026-11-30 | **Login wall labeled** | `text_extract.py` (`publisher login wall`), `page_fetcher.py`, public `paywalled` on the article card, HeraldFox "Paywalled" / "De pago" by the title. SPEC amendment 02 (R21, R22). Owner: no ticket ref. Not deployed. |
| 2026-11-29 | **Partner article API routed, not specced. Co-author lines stripped elsewhere** | No code in this repo. Feeds are plain HTTP; the model key is only for summaries, desk briefs, picks, and offer drafts. Intake not run. Force-pushed rewritten history on `tools-teleprompt`, `system-billing`, `CODEIVA`, `pilo.ai.logicbison`, `tools-transcript`, `pilo.ai.ui.logicbison`. Repo search for `cursoragent@cursor.com` is 0 on each. Account search still listed 34 old SHAs, including `395c72a`, which has diverged from the new `pilo.ai.logicbison` main `cd4abcb`. |
| 2026-11-26 | **AI spend leak hunt + fail-closed switch** | `ai_client.py` (env `AI_ENABLED` is the master switch over the admin row), `settings.py` (`ai_enabled` default `False`), `fetcher.py` + `provisioning/domain/profile.py` (source credentials only from `FEED_*`); tests `test_an_admin_override_cannot_enable_a_disabled_deployment`, `test_a_source_cannot_send_the_apps_own_secrets`, `test_a_profile_only_names_feed_secrets`. Gates: ruff/format/mypy clean, **306 passed**. Not deployed. Evidence: `tmp/20261125-spent20/` (untracked). |
| 2026-11-16 | **provider-call log** | `ai_client.py` logs `ai.call` for every request that is sent. Key, prompt, and reply omitted. Tests: 401 logs one line; AI off logs none. Spend on `heraldfox-prd` still unattributed. Not deployed. |
| 2026-11-14 | **M22 verified + repaired (later session)** | `@code-verify milestone - M22` **fail** → `@code-repair repair - from milestone` → **pass with gaps**. `ai_budget.py`: `_ensure_rows` inherits a still-active halt from the immediately preceding bucket and commits in its own transaction (a denied `reserve` rolls back, so the rows — and the halt the panel must show — used to vanish); `snapshot` materialises the period. `tests/integration/test_ai_budget.py` +2 (`test_an_indefinite_halt_survives_a_bucket_rollover`, `test_an_expired_breaker_halt_is_not_carried_into_a_new_bucket`) → api **302 passed**. `e2e/admin.spec.ts` reads `AI_MONTHLY_BUDGET_USD` / `AI_DAILY_TOKEN_LIMIT` from env instead of literals `"1"` / `"300000"` → admin e2e **8/8**. `ops/prometheus/alerts.yml`: `AiBudgetBurn` retuned to `0.125`, new `AiCapReached` + `AiHalted` (11 rules). `.work/standards/20261105-observability-spec.md` registers `ai_budget_spent_usd`, `ai_budget_remaining_usd`, `ai_limit_remaining`, `ai_denied_total`. `UNKNOWNS.md` **U36** opened. MOD-06 addendum in `20261113-mod06-m22-ai-limits.md`. Redirected: ingestion SPEC R19 → `@feature-spec amend`; plan §19 statuses, missing `M22-T13/T14`, `NFR-cost`, FR traces, doc 04 NFR-10 → `@plan-repair master` |
| 2026-11-14 | **M22 complete (deployed; verification deferred by owner)** | migration `023_ai_usage_ledger.sql` (`ai_usage`: day + month rows, requests/tokens/USD, held columns, halt columns); `ai_budget.py` rewritten off Redis onto Postgres (atomic two-bucket reserve under row locks, settle / release / worst-case booking, `halt` / `resume` / `snapshot`, token+request+USD caps); `ai_client.py` (limits in `AIConfig`, 401/403/402 halt, consecutive-failure breaker, `stop_reason`, `ai_denied_total` + `ai_limit_remaining` metrics, day-independent calendar validation); `ingest.py` (attempts spend the allowance, pool abandoned on a stop, `summary_attempts` + `ai_stopped` stats); `queue.py` (`select_desks` weighted-random rotation + rotation window); `settings.py` / `overrides.py` (6 caps + 2 rotation knobs, all overridable); `ai_settings.py` (ledger payload, daily ≤ monthly validation, `POST /v1/admin/ai/resume`, audit `ai.halt.resume`); `platform/migrations.py` (`pg_advisory_xact_lock`); admin AI tab (caps form, usage table, halt banner, resume) + 26 EN/ES keys; `e2e/admin.spec.ts`; +25 tests / 5 updated; `docs/ai-cost.md` rewritten; `docs/api/openapi.v1.json` regenerated; `.env.{example,dev,prd}` (10 new `AI_*` keys, aligned, `env-sync` PASS); `.work/reports/20261113-ai-spend-verification.md` (2 addenda) + `20261113-mod06-m22-ai-limits.md`; `QWEN.md` adapter (owner-committed `805df3d`). Committed `e38dde0`, pushed, deployed to prd |
| 2026-11-11 | **M21 complete (verified + deployed)** | `ai_budget.py` (atomic reserve/settle, fail-closed, cache-hit pricing), `offpeak.py` (two published peak blocks), budget-aware allowance in `ai_client.py`/`ingest.py`, per-channel `ai_summaries_enabled` (migration **021**), `/v1/admin/ai` + `platform/overrides.py` (migration **022**, 5 s cache, audited), admin "AI spend" tab, `docs/ai-cost.md`; `@code-verify milestone` **pass with gaps** (277 api tests, web 610 keys, MOD-06 output validated; M3 review gap waived by owner); deployed to prd as **`b7d3506`** |
| 2026-11-09 | **M15 brand surfaces (complete)** | `apps/web/public/brand/{heraldfox-emblem,heraldfox-lockup,icon-tile}.png`; `apps/web/src/app/{favicon.ico,icon.png,apple-icon.png}` (file-based metadata); `components/lobby/shell.tsx` + `lobby.css` masthead/footer marks (32/28/24 px, `.lb-brand-mark` retired); `e2e/accessibility.spec.ts` brand assertions; `middleware.ts` matcher excludes `brand/`, `icon.png`, `apple-icon.png`; "HeraldFox" one word in `messages/{en,es}.json`, `bin/start.sh`, `apps/api/tests/unit/test_notify.py`; full plan **v1.7** (M15 T1..T7 done), NEXT iteration closed with MOD-06 code output |
| 2026-11-09 | plan-drift fixes (@x-director) | full plan **v1.6** (missing `M15-T8` row added, G1 → `M15-T1..T8`); brand-assets plan corrected (decision-1 header, tracked-art claim, `convert` + `-fuzz 2%` derivation, lockup 1265×921); NEXT gained the plan-verification block and the MOD-06 output; HANDOFF + HANDOFF_UI x-director records |
| 2026-11-09 | responsive fix (M15-T8) | lobby desk board kept three columns (languages column dropped by the owner) and stopped clipping its last column at 1024-1440 px; masthead wraps under 720 px so a 390 px document no longer scrolls sideways; regression test in `e2e/lobby.spec.ts` |
| 2026-11-09 | improvement planning | `.work/plans/20261109-next-improvement.md` (4 tracks), `.work/features/fetch-safety/20261109-SPEC.md`, `.work.ui/plans/20261109-brand-assets.md`; content audit of 676 articles from the 2026-11-07 bundle; M15 planned in the full plan + `## Current iteration` in NEXT |
| 2026-11-07 | email | pilo-mail gateway transport lanes, `info@links.heraldfox.com`, DKIM/DMARC pass, real delivery |
| 2026-11-07 | restore hardening | `init-env` DB/Redis passwords + URL sync, preflight email lane, menu restore `--all`, bundle drill |
| 2026-11-07 | production deploy | `vmi3435240` (169.58.4.85): stack up, data restored, HTTP-only nginx; TLS template fix |
| 2026-11-07 | footer credit | LogicBison mark + wordmark on channel, lobby and admin footers |
| 2026-11-07 | production edge | channel subdomains behind host nginx (ADR 015), `start.sh` domains/certs/preflight/hosts, dev→prd bundle backup+restore, `docs/domains.md`, `docs/guides/migrate-dev-to-prod.md` |
| 2026-11-07 | apex site | lobby + services + network legal pages (ADR 016), `GET /v1/desks`, migration 016 (`surface`, `desk_enter`), 140 `lobby.*` keys, `e2e/lobby.spec.ts`, apex sitemap/robots |
| 2026-11-07 | lobby review | four defects fixed from owner screenshots (anchor-colour specificity, page-relative section links, `{desks}` placeholder, form-field contrast), contact form added (D-020), "no ads" claims replaced (D-021) |
| 2026-11-07 | operational gates | channel inventory made environment-free and CI-gated, outcome-based request logging, dev log rotation, Playwright libs baked into `Dockerfile.dev` |
| 2026-11-05 | implementation | `apps/api` full service: platform, channels, sources, articles, publishing, editorial, worker, CLI; migrations 001-003; config scoring/seeds/prompts |
| 2026-11-05 | implementation | `apps/web` full Next app: themes, EN/ES, SEO, public pages, admin console, lead/contact forms, proxy, middleware |
| 2026-11-05 | verification | API 77 tests, web lint/type/build, Playwright public/axe, OpenAPI snapshot, AI smoke, backup/restore drill |
| 2026-11-05 | template | `POST /v1/admin/industries`, channels admin tab, `docs/adding-an-industry.md`, verification doc |
| 2026-11-05 | ops | runbooks, launch checklist, security review, restore drill, Prometheus alerts, Grafana dashboards, k6 |
| 2026-11-05 | isolation | random host ports, per-project `*-net`/`*-data`, DB/Redis internal-only |
| 2026-11-05 | custom subjects | `cybersecurity` + `stem-cell` channels from profiles only; 32 verified feeds |
| 2026-11-05 | docs | `docs/guides/switching-channels.md` quick reference; UI skin refresh brief |
| 2026-11-05 | lead magnet | `ProofStrip`, `TrustBlock`, `BriefSignup` components wired to channel home + article (all 7 channels, EN/ES); recommendations in `.work.biz/strategy/20261105-lead-magnet-recommendations.md` |
| 2026-11-05 | lead qualification | migration 008 (`leads.qualification` + per-channel `cta.qualify`), API field, `LeadForm` select, deployment profiles synced, 1 new contract test |
| 2026-11-05 | ui foundation | `.work.ui/plans/foundation/01-04`, `tokens.json` (74 DTCG), certified screen-spec-ready; 7 channel-home SPECs |
| 2026-11-05 | skins | `skins.ts` + `skins.css` + 7 motifs + 7 emblems + 7 photos; four coverage rhythms; dark scheme |
| 2026-11-05 | ui v2 | lead-gen reference intake (`ellevest`, `hubspot`, `leadpages`) + `editorial-conversion` build; direction **Approved**; 10 SPECs bound; all ten reviewed/amended → `Review`; open/full-bleed layout, balanced CSS columns, clear filled forms; `e2e/layout.spec.ts`; 57 e2e / 1 skipped, 80 pages zero overflow, token-lint 0 raw literals |
| 2026-11-05 | channel expansion | manufacturing, energy, retail profiles + 5/4/4 sources; Forge/Grid/Market skins + SVG bands + emblems; 10-row reference map; 45/45 sources verified; `pnpm check` 10/10 |
| 2026-11-05 | channel inventory | `docs/channel-inventory.md` generated from `/v1/industries` (10 channels, EN/ES URLs, layout, default); `apps/web/scripts/channel-inventory.mjs` + `bin/channels.sh`; `./bin/start.sh test` fails when stale |
| 2026-11-05 | visual verify | `@ui-visual-verify milestone`: **pass with gaps** on 10 channels; UIS-07/10 done; 57 e2e / 1 skipped; axe 11/11; report in `.work.ui/reports/20261105-visual-verify-milestone.md` |
| 2026-11-05 | session close | commit + push; handoff/next refreshed |
| 2026-11-05 | lead-gen rungs | migration 010 (`question`/`asset` kinds, 3 funnel events); `AskQuestion` rung on articles; `AssetOffer` waitlist (legal regulatory calendar); `/{industry}/briefs` archive; `/{industry}/topic/{slug}` hubs; UTM capture on all lead forms; disposable-domain rejection |
| 2026-11-05 | funnel read-out | `GET /v1/admin/funnel` (stages, rates, per-channel, placement mix) + admin Funnel tab; OpenAPI snapshot regenerated; contract tests added |
| 2026-11-05 | biz offers | `.work.biz/strategy/20261105-offer-and-leadgen-brief.md` (S1-S4, I1-I5, R1-R12, packages for ai/ui) + `20261105-product-feasibility-verification.md` (per-channel feasibility, jurisdiction matrix, V1-V10 claim audit) |
| 2026-11-05 | spec approval | operator approved all ten channel-home SPECs (`Review` -> `Approved`); SPEC headers + `HANDOFF_UI`/`NEXT_UI` updated |
| 2026-11-05 | a11y audit | `@ui-accessibility-audit milestone`: **pass** on 30 URLs (10 channels EN/ES + flows + articles); 0 critical/serious; 2 moderate best-practice (nav labels, CTA landmark); report + `HANDOFF_UI`/`NEXT_UI` updated |
| 2026-11-05 | a11y fixes | F1 footer `nav.footer` label (en/es catalogs, 269 keys) + F2 CTA `<aside>` -> `<section>`; axe re-scan 8 pages 0 violations (incl. best-practice); F3 in ten SPEC amendments; F4/F5 left as debt |
| 2026-11-05 | CATALOG init | `.work.ui/design-system/CATALOG.md` rebuilt from foundation doc 03: 21 rows, DTCG token names, behavior sources, APG patterns, states, a11y notes |
| 2026-11-05 | S0 primitives | 10 files under `apps/web/src/components/ui/`; LeadForm/ContactForm/BriefSignup/TrustBlock/TopicRail/Notices refactored; field errors wired via `aria-invalid`/`aria-describedby` |
| 2026-11-05 | imagery | 10/10 photographic bands; retail/energy/manufacturing replaced SVG line-art with CC BY/BY-SA photos (credits.json); report `.work.ui/reports/20261105-imagery-audit.md` |
| 2026-11-06 | M9 asset card test | `cta.asset` in channel config (migration 011 + profiles), card resolved from config, brief rung suppressed where an asset exists, SPEC amendment 01, e2e coverage; D-008/D-009 recorded |
| 2026-11-06 | M9 gap fixes + repair | plan v1.2 with M9; coverage card clamp (energy 330px -> 85px, worst channel 178px); full suite 59 passed / 1 skipped |
| 2026-11-06 | biz scope | `.work.biz/plans/plan_kev-digest.md` (KEV digest MVP scope), D-003…D-009, 14-day window pre-registered |
| 2026-11-06 | M10 topics | three digital-tech topics on the cybersecurity profile, `placement="topic"` attribution, migration 012 + unit test, D-010/D-014 |
| 2026-11-06 | M11 channel | `digital-technology` profile, `datacenter` skin (motif/scene/CC BY-SA photo), 6 grade-A feeds, 26 EN + 1 ES items, inventory at 11 channels, e2e + docs |
| 2026-11-06 | M12 channel automation | migration 013; per-channel fetch cadence + pause; four free-offer switches; admin Channels editor; public offer gating; 124 API tests, 87 Playwright |
| 2026-11-06 | M14 lead attribution | migration 015; contact/lead country + session + UTM; Contacts tab; privacy copy; 143 API tests |
| 2026-11-06 | M13 offer generation | migration 014; Federal Register + CISA KEV adapters; AI draft with fallback; automatic scheduling; CLI + admin API + Offers tab; reviewer-gated publish; public reference pages; 139 API tests; email remains |

---

## Explicit unknowns (promoted from UNKNOWNS)

| # | Unknown | Blocks | Owner |
|---|---|---|---|
| U1 | Brand name across surfaces (apex ratified as **HeraldFox**, one word, per owner 2026-11-09; channels unchanged) | consistency | owner |
| U8 / U20 | Email delivery — integrated and tested through the gateway; the weekly-brief campaign is still unbuilt | brief campaign, G1 | owner |
| D-005 / U19 | Named reviewers — holds the reviewer signature line in the services copy | content-generation claim, G2 | owner |
| U9 | Analytics/consent vendor | lobby funnel depth beyond first-party | owner |
| U10 | Traffic baseline | lobby keep/kill thresholds | owner |
| U32 | Who takes the service scope call, and what reply is committed to | services band | owner |
| U33 | Service pricing shape (per desk, per issue, per audience) | pilot SKU | owner |
| U34 | Whether `www` should serve the lobby or 301 to the apex | edge config | owner |
| U35 | Which consumer of the retired shared key burned ~600 M tokens on 2026-11-11→12 (not this repo: its worst case is ~0.22 M) | cost attribution | owner |
| U36 | Worker `/metrics` exporter and/or a deployed Prometheus: every `ai_*` and `ingest_*` series is emitted in the worker process, which has no exporter, so `ops/prometheus/alerts.yml` and the three dashboards read nothing | alerting on the money path (ingestion R19), O22 | owner |

## Cross-framework action (@x-director)

Lead generation remains integrated (ADR 013, FR-17): one primary CTA per page,
consent-first lead form, partner routing, DSAR export/erase, funnel events, and
lead dashboards/alerts. UI foundation and biz strategy docs remain in
`.work.ui/` and `.work.biz/`.

### 2026-11-05 — UI v2 via lead-generation reference intake

**Request:** "use x-director to improve the UI with the recently updated UI Agent OS Framework, using the lead-generation references/skills now available in 'ui' os" → "too many boxes, too many rounded corners... forms confusing... unbalanced columns".
**Frameworks involved:** `.ai`, `.ai.ui`
**Classified bucket(s):** cross-framework (ui primary; engineering for build/verify)
**Executed:**
1. `@ui-reference-intake scan/dna/synthesize` — `ellevest`, `hubspot`, `leadpages` → DNA docs + direction `editorial-conversion` (Approved 2026-11-05).
2. `@ui-component-build` (applied under operator's continue instruction) — open editorial layout, full-bleed bands, sharp corners, balanced CSS columns, per-channel CTA placement, filled forms.
3. Verification — production build; Playwright 57 passed / 1 skipped; `e2e/layout.spec.ts` 30 checks; 80 pages 200 + zero overflow; `pnpm lint/typecheck/check` green; token-lint 0 raw.
4. Operator approved the direction + bind package; composition tokens added to `tokens.json` (84, schema-valid); ten SPECs §13/§11 bound with `exampleIds: N/A` waiver; `SCREEN_REFERENCE_MAP.md` created; reference audit PASS.
5. `@ui-screen-spec review` run across all ten channels; 7 SPEC-vs-build mismatches amended in each §3/§4/§5/§8/§11/§12/§13; re-check PASS 10/10; all statuses `Review` (approval still operator’s).
6. Added `manufacturing`, `energy`, `retail`: profiles applied to dev, 45/45 sources verified, Forge/Grid/Market skins, three bound/reviewed SPECs; 57 e2e / 1 skipped; 80 pages 200 + no overflow.
7. Channel inventory is generated from the API (`docs/channel-inventory.md`, `bin/channels.sh`); `./bin/start.sh test` runs `--check` and fails on a stale list.
8. Visual fix after review: Sanctuary CTA opened (transparent, accent rule), skin-level hero/story radius+shadow removed, proof/conversion borders removed, health coverage moved to 2 balanced columns, Sentinel dark-scheme link/eyebrow contrast fixed; axe 11/11.
9. Visual verify milestone: pass with gaps; UIS-07 (ship_with_notes) + UIS-10 (ship) done; 40 layout checks, 11 axe pages; square-surface + no-motif regressions enforced.
**Coordination notes:** UI + channel data; no API/schema code changes. `.work.ui/` artifacts + `apps/web` code + `apps/api/config/deployments/*.json`; no protected files edited.
**Blockers:** none for the build; all ten SPECs are in `Review` pending operator approval.
**Next recommended:** approve the ten `Review` SPECs; close the new channels' content gaps; then `@ui-visual-verify milestone` + `@ui-accessibility-audit milestone`.

---

## Cross-framework action (@x-director)

**Date:** 2026-11-06
**Request:** "resolve all gaps"
**Frameworks involved:** .ai, .ai.ui (delegated to .ai; no ui-director run — the design rule was an operator decision, D-008)
**Classified framework bucket(s):** cross-framework (engineering + ui)
**Routing confidence:** high
**Preflight (frameworks installed):** .ai yes | .ai.ui yes | .ai.biz yes | .ai.soc yes (unused) | .ai.cto no | .ai.flutter no | .ai.mlt no
**Executed:**
1. `@ai-director` — R16 literal: `industries.cta.asset` (channel config) seeded by `apps/api/migrations/011_seed_asset_offers.sql`, profiles updated, `/v1/news/bundle` passthrough asserted in `test_bundle.py`; web resolves the card from `channel.cta.asset`. Decision D-009 supersedes D-007.
2. `@ai-director` (ui rule by operator decision D-008) — one secondary rung: the brief signup no longer renders where `cta.asset` is set; SPEC R16 amended; e2e asserts the rule on four channels.
3. `@ai-director` — plan traceability: M9 added to `.work/plans/full/20261105-full-plan.md` §19 (v1.2) with a traceability row; the waiver is now retired.
4. Re-verified: api 111 passed, web lint/type/check clean, migration 011 `applied: 1` then `applied: 0`, full Playwright 58 passed / 1 skipped / 1 failed.
**User correction:** none
**Coordination notes:** the design rule was taken natively (single-model) rather than routed to `@ui-director`; recorded so the routing is auditable.
**Blockers:** `layout.spec.ts:31` energy coverage balance fails on new content (330px vs 260) — not caused by M9 (ingestion at 16:03, after the 15:58 green run; energy renders neither card nor asset). Needs a separate layout decision.
**Next recommended:** `@code-implementation complete`, then `@session-control close commit` split in two (apps/, then `.work*`).

---

## Known residual risks

| Risk | Why it matters | Mitigation |
|------|----------------|------------|
| TLS reload not re-verified | the host rejected the first 443 config on duplicate session directives; the template is fixed, but `nginx -t`, reload and `certs --check` still need to pass | O9 is the first step next session |
| nginx config validated syntactically only | `nginx -t` passes but no request has gone through the real edge | `start.sh hosts` runs the same contract over HTTP once the host proxy is live |
| CI inventory gate unapproved | the step would run on the next PR before the owner signs off | listed as O10 |
| Brand string split | apex says **HeraldFox** (one word, owner 2026-11-09), channel footers still say System News | D-018 with a 2026-12-15 outcome date |
| Scheduler can park a channel | a run stuck in `queued`/`running` blocks that channel until a worker restart; orphan recovery runs only at start (`queue.py:42-63`, `repo.py:285-293`) | cadence verified 2026-11-09 (720 min, all 11 channels); sweep proposed in the M15 block |
| Emblem source PNG is 599 KB | `public/brand/heraldfox-emblem.png` is served raw wherever `next/image` is not used (footer/OG-less paths) | masthead + footer both use `next/image`; measured `naturalWidth=32` at render, so a resized variant is what ships |
| Favicon caching per origin | browsers cache `favicon.ico` per origin, so a re-derived icon needs a hard refresh on each of 11 subdomains | accept; re-check with a cache-busting query during verification |
| Tile colour `#0b1220` assumed | the derived `icon.png`/`apple-icon.png` are flattened on it; UI plan §5 decision 2 is still owner-open | measured corner is `srgb(11,18,32)`; re-derive if the owner picks another colour |
| Worker inherits the API healthcheck | fixed 2026-11-10: `healthcheck: {disable: true}` on the worker service in `docker-compose.prd.yml`; `ps` now reports it plain `Up` | — |
| Empty env values | env-sync materialises `KEY=` for every unset key; an empty int broke the prd API import on 2026-11-10 | guard deployed in `e322788` (blank non-string = default), proved in the container; the host's `.env.prd` keeps `LOG_SLOW_REQUEST_MS=1000` |
| Playwright output recompiles dev | `apps/web/test-results/` sits inside the bind-mounted `/app`; one write triggers a Next compile + "Fast Refresh had to perform a full reload", which can knock out a running test (pre-existing, gitignored) | clean `test-results/` before a suite run; run the gate suite against a **production** build in a throwaway container |
| `pnpm build` clobbers the dev `.next` | `.next` is the named volume `system-news-dev_web_next_v2` and the dev container's entrypoint is `pnpm dev`; a build inside it overwrites the running build (this happened 2026-11-09 and 404'd every asset until wiped) | never run `pnpm build` in the dev container — use `docker compose run --rm --no-deps -v system-news-dev_web_next_prod_v2:/app/.next web` |

- Single VPS SPOF (R4); volume restore drilled, prd deploy/rollback not drilled.
- Feed licensing/terms (U11) and Spanish coverage (R17) remain owner inputs.
- The UI has ten channels/skins, a verified editorial-conversion v2 build, an **Approved** direction with all ten SPECs **approved**, a passed a11y milestone audit, shipped S0 primitives, and photographic bands on all ten channels. Storybook, the P1 primitives (`Skeleton`, `Toc`) and the vision tier remain open.
- Channel coverage is uneven at the edges, not empty: the thinnest locale is digital-technology ES (16 items), then retail ES (24). All eleven channels use licensed photos; profiles are applied to dev, not prd; legal/terms review (U11) still applies.
- The cybersecurity channel uses a dark scheme; fill/border contrast of the new conversion fields was checked visually, but the matrix is not yet in `check-themes.mjs`.
- Photo licences are recorded per file (`apps/web/public/photos/credits.json`); four channels are CC BY/BY-SA and depend on the in-caption credit staying rendered (financial, cybersecurity, stem-cell, plus retail, energy, manufacturing).
- AI summaries are fail-open; some items are intentionally left without a
  summary when validation rejects output.
- CI is written but has not run on GitHub yet.
- prd stack is up on 169.58.4.85 with the data restored; TLS and a rollback drill remain.
- `k6` and Lighthouse budgets are scripts only; no prd measurement yet.
- E2E runs against a production build; run `pnpm build` before `pnpm test`.
- AI validation intentionally rejects some provider output; those items publish
  without a summary.
- **Brief promise ahead of the system:** the weekly brief copy promises a Monday email; delivery lands before production (owner-owned). Until it exists, capture is ahead of fulfilment.
- **Asset scope is US + EU only.** No Asia source coverage, no JP/KR/ZH translation, and the logistics rate index is not buildable (licensed data) - replaced by a port/customs digest per the feasibility doc.
- **Empty archive on purpose:** `/{industry}/briefs` renders an honest empty state until the first issue publishes.

---

## Next action

**M22 is complete and live; the verifier is still owed.** prd runs **`e38dde0`**: https on every host,
migrations 001–023, the `ai_usage` ledger empty and waiting, six caps in force
(300 k tokens/day, 6 M/month, 400 requests/day, 12 k/month, $0.25/day, $3/month), desk rotation at
2 per 60 minutes, and `AI_ENABLED=false` — so prd fetches and publishes but makes **no** provider call
until the owner funds the key and flips the switch in `/admin` → AI spend (**O18**).

Next session: `@code-verify milestone - M22` (the owner deferred it), which should also close the M3
money-path review gap carried since M21 — this is the second change to that path with no named
architect review. Then a first funded run to confirm the caps, the rotation and the ledger against a
real invoice. Dev stays halted on `auth_401` as the safe parking spot (**O20**). Operator lane:
**O18** fund + enable, **O19** find the other consumer of the retired key, **O15** `SMTP_FROM`.

## Cross-framework action (@x-director)

Lead generation remains integrated (ADR 013, FR-17): one primary CTA per page,
consent-first lead form, partner routing, DSAR export/erase, funnel events, and
lead dashboards/alerts. UI foundation and biz strategy docs remain in
`.work.ui/` and `.work.biz/`.

### 2026-11-05 — UI v2 via lead-generation reference intake

**Request:** "use x-director to improve the UI with the recently updated UI Agent OS Framework, using the lead-generation references/skills now available in 'ui' os" → "too many boxes, too many rounded corners... forms confusing... unbalanced columns".
**Frameworks involved:** `.ai`, `.ai.ui`
**Classified bucket(s):** cross-framework (ui primary; engineering for build/verify)
**Executed:**
1. `@ui-reference-intake scan/dna/synthesize` — `ellevest`, `hubspot`, `leadpages` → DNA docs + direction `editorial-conversion` (Approved 2026-11-05).
2. `@ui-component-build` (applied under operator's continue instruction) — open editorial layout, full-bleed bands, sharp corners, balanced CSS columns, per-channel CTA placement, filled forms.
3. Verification — production build; Playwright 57 passed / 1 skipped; `e2e/layout.spec.ts` 30 checks; 80 pages 200 + zero overflow; `pnpm lint/typecheck/check` green; token-lint 0 raw.
4. Operator approved the direction + bind package; composition tokens added to `tokens.json` (84, schema-valid); ten SPECs §13/§11 bound with `exampleIds: N/A` waiver; `SCREEN_REFERENCE_MAP.md` created; reference audit PASS.
5. `@ui-screen-spec review` run across all ten channels; 7 SPEC-vs-build mismatches amended in each §3/§4/§5/§8/§11/§12/§13; re-check PASS 10/10; all statuses `Review` (approval still operator’s).
6. Added `manufacturing`, `energy`, `retail`: profiles applied to dev, 45/45 sources verified, Forge/Grid/Market skins, three bound/reviewed SPECs; 57 e2e / 1 skipped; 80 pages 200 + no overflow.
7. Channel inventory is generated from the API (`docs/channel-inventory.md`, `bin/channels.sh`); `./bin/start.sh test` runs `--check` and fails on a stale list.
8. Visual fix after review: Sanctuary CTA opened (transparent, accent rule), skin-level hero/story radius+shadow removed, proof/conversion borders removed, health coverage moved to 2 balanced columns, Sentinel dark-scheme link/eyebrow contrast fixed; axe 11/11.
9. Visual verify milestone: pass with gaps; UIS-07 (ship_with_notes) + UIS-10 (ship) done; 40 layout checks, 11 axe pages; square-surface + no-motif regressions enforced.
**Coordination notes:** UI + channel data; no API/schema code changes. `.work.ui/` artifacts + `apps/web` code + `apps/api/config/deployments/*.json`; no protected files edited.
**Blockers:** none for the build; all ten SPECs are in `Review` pending operator approval.
**Next recommended:** approve the ten `Review` SPECs; close the new channels' content gaps; then `@ui-visual-verify milestone` + `@ui-accessibility-audit milestone`.

---

## Cross-framework action (@x-director)

**Date:** 2026-11-06
**Request:** "resolve all gaps"
**Frameworks involved:** .ai, .ai.ui (delegated to .ai; no ui-director run — the design rule was an operator decision, D-008)
**Classified framework bucket(s):** cross-framework (engineering + ui)
**Routing confidence:** high
**Preflight (frameworks installed):** .ai yes | .ai.ui yes | .ai.biz yes | .ai.soc yes (unused) | .ai.cto no | .ai.flutter no | .ai.mlt no
**Executed:**
1. `@ai-director` — R16 literal: `industries.cta.asset` (channel config) seeded by `apps/api/migrations/011_seed_asset_offers.sql`, profiles updated, `/v1/news/bundle` passthrough asserted in `test_bundle.py`; web resolves the card from `channel.cta.asset`. Decision D-009 supersedes D-007.
2. `@ai-director` (ui rule by operator decision D-008) — one secondary rung: the brief signup no longer renders where `cta.asset` is set; SPEC R16 amended; e2e asserts the rule on four channels.
3. `@ai-director` — plan traceability: M9 added to `.work/plans/full/20261105-full-plan.md` §19 (v1.2) with a traceability row; the waiver is now retired.
4. Re-verified: api 111 passed, web lint/type/check clean, migration 011 `applied: 1` then `applied: 0`, full Playwright 58 passed / 1 skipped / 1 failed.
**User correction:** none
**Coordination notes:** the design rule was taken natively (single-model) rather than routed to `@ui-director`; recorded so the routing is auditable.
**Blockers:** `layout.spec.ts:31` energy coverage balance fails on new content (330px vs 260) — not caused by M9 (ingestion at 16:03, after the 15:58 green run; energy renders neither card nor asset). Needs a separate layout decision.
**Next recommended:** `@code-implementation complete`, then `@session-control close commit` split in two (apps/, then `.work*`).

---

## Known residual risks

| Risk | Why it matters | Mitigation |
|------|----------------|------------|
| TLS reload not re-verified | the host rejected the first 443 config on duplicate session directives; the template is fixed, but `nginx -t`, reload and `certs --check` still need to pass | O9 is the first step next session |
| nginx config validated syntactically only | `nginx -t` passes but no request has gone through the real edge | `start.sh hosts` runs the same contract over HTTP once the host proxy is live |
| CI inventory gate unapproved | the step would run on the next PR before the owner signs off | listed as O10 |
| Brand string split | apex says **HeraldFox** (one word, owner 2026-11-09), channel footers still say System News | D-018 with a 2026-12-15 outcome date |
| Scheduler can park a channel | a run stuck in `queued`/`running` blocks that channel until a worker restart; orphan recovery runs only at start (`queue.py:42-63`, `repo.py:285-293`) | cadence verified 2026-11-09 (720 min, all 11 channels); sweep proposed in the M15 block |
| Emblem source PNG is 599 KB | `public/brand/heraldfox-emblem.png` is served raw wherever `next/image` is not used (footer/OG-less paths) | masthead + footer both use `next/image`; measured `naturalWidth=32` at render, so a resized variant is what ships |
| Favicon caching per origin | browsers cache `favicon.ico` per origin, so a re-derived icon needs a hard refresh on each of 11 subdomains | accept; re-check with a cache-busting query during verification |
| Tile colour `#0b1220` assumed | the derived `icon.png`/`apple-icon.png` are flattened on it; UI plan §5 decision 2 is still owner-open | measured corner is `srgb(11,18,32)`; re-derive if the owner picks another colour |
| Worker inherits the API healthcheck | fixed 2026-11-10: `healthcheck: {disable: true}` on the worker service in `docker-compose.prd.yml`; `ps` now reports it plain `Up` | — |
| Empty env values | env-sync materialises `KEY=` for every unset key; an empty int broke the prd API import on 2026-11-10 | guard deployed in `e322788` (blank non-string = default), proved in the container; the host's `.env.prd` keeps `LOG_SLOW_REQUEST_MS=1000` |
| Playwright output recompiles dev | `apps/web/test-results/` sits inside the bind-mounted `/app`; one write triggers a Next compile + "Fast Refresh had to perform a full reload", which can knock out a running test (pre-existing, gitignored) | clean `test-results/` before a suite run; run the gate suite against a **production** build in a throwaway container |
| `pnpm build` clobbers the dev `.next` | `.next` is the named volume `system-news-dev_web_next_v2` and the dev container's entrypoint is `pnpm dev`; a build inside it overwrites the running build (this happened 2026-11-09 and 404'd every asset until wiped) | never run `pnpm build` in the dev container — use `docker compose run --rm --no-deps -v system-news-dev_web_next_prod_v2:/app/.next web` |

- Single VPS SPOF (R4); volume restore drilled, prd deploy/rollback not drilled.
- Feed licensing/terms (U11) and Spanish coverage (R17) remain owner inputs.
- The UI has ten channels/skins, a verified editorial-conversion v2 build, an **Approved** direction with all ten SPECs **approved**, a passed a11y milestone audit, shipped S0 primitives, and photographic bands on all ten channels. Storybook, the P1 primitives (`Skeleton`, `Toc`) and the vision tier remain open.
- Channel coverage is uneven at the edges, not empty: the thinnest locale is digital-technology ES (16 items), then retail ES (24). All eleven channels use licensed photos; profiles are applied to dev, not prd; legal/terms review (U11) still applies.
- The cybersecurity channel uses a dark scheme; fill/border contrast of the new conversion fields was checked visually, but the matrix is not yet in `check-themes.mjs`.
- Photo licences are recorded per file (`apps/web/public/photos/credits.json`); four channels are CC BY/BY-SA and depend on the in-caption credit staying rendered (financial, cybersecurity, stem-cell, plus retail, energy, manufacturing).
- AI summaries are fail-open; some items are intentionally left without a
  summary when validation rejects output.
- CI is written but has not run on GitHub yet.
- prd stack is up on 169.58.4.85 with the data restored; TLS and a rollback drill remain.
- `k6` and Lighthouse budgets are scripts only; no prd measurement yet.
- E2E runs against a production build; run `pnpm build` before `pnpm test`.
- AI validation intentionally rejects some provider output; those items publish
  without a summary.
- **Brief promise ahead of the system:** the weekly brief copy promises a Monday email; delivery lands before production (owner-owned). Until it exists, capture is ahead of fulfilment.
- **Asset scope is US + EU only.** No Asia source coverage, no JP/KR/ZH translation, and the logistics rate index is not buildable (licensed data) - replaced by a port/customs digest per the feasibility doc.
- **Empty archive on purpose:** `/{industry}/briefs` renders an honest empty state until the first issue publishes.

---

## Next action

Production is live on `8af2a83` with TLS and migrations 017–020. Two follow-ups: commit +
rebuild the blank-env guard (`apps/api/src/news_api/platform/settings.py`), and disable the
worker's inherited healthcheck. Then the owner lane: `FETCH_PACING=shadow` for one week (already
set on prd), **O15** `SMTP_FROM`, and the D-trial read of the next natural refresh.

## Cross-framework action (@x-director)

Lead generation remains integrated (ADR 013, FR-17): one primary CTA per page,
consent-first lead form, partner routing, DSAR export/erase, funnel events, and
lead dashboards/alerts. UI foundation and biz strategy docs remain in
`.work.ui/` and `.work.biz/`.

### 2026-11-05 — UI v2 via lead-generation reference intake

**Request:** "use x-director to improve the UI with the recently updated UI Agent OS Framework, using the lead-generation references/skills now available in 'ui' os" → "too many boxes, too many rounded corners... forms confusing... unbalanced columns".
**Frameworks involved:** `.ai`, `.ai.ui`
**Classified bucket(s):** cross-framework (ui primary; engineering for build/verify)
**Executed:**
1. `@ui-reference-intake scan/dna/synthesize` — `ellevest`, `hubspot`, `leadpages` → DNA docs + direction `editorial-conversion` (Approved 2026-11-05).
2. `@ui-component-build` (applied under operator's continue instruction) — open editorial layout, full-bleed bands, sharp corners, balanced CSS columns, per-channel CTA placement, filled forms.
3. Verification — production build; Playwright 57 passed / 1 skipped; `e2e/layout.spec.ts` 30 checks; 80 pages 200 + zero overflow; `pnpm lint/typecheck/check` green; token-lint 0 raw.
4. Operator approved the direction + bind package; composition tokens added to `tokens.json` (84, schema-valid); ten SPECs §13/§11 bound with `exampleIds: N/A` waiver; `SCREEN_REFERENCE_MAP.md` created; reference audit PASS.
5. `@ui-screen-spec review` run across all ten channels; 7 SPEC-vs-build mismatches amended in each §3/§4/§5/§8/§11/§12/§13; re-check PASS 10/10; all statuses `Review` (approval still operator’s).
6. Added `manufacturing`, `energy`, `retail`: profiles applied to dev, 45/45 sources verified, Forge/Grid/Market skins, three bound/reviewed SPECs; 57 e2e / 1 skipped; 80 pages 200 + no overflow.
7. Channel inventory is generated from the API (`docs/channel-inventory.md`, `bin/channels.sh`); `./bin/start.sh test` runs `--check` and fails on a stale list.
8. Visual fix after review: Sanctuary CTA opened (transparent, accent rule), skin-level hero/story radius+shadow removed, proof/conversion borders removed, health coverage moved to 2 balanced columns, Sentinel dark-scheme link/eyebrow contrast fixed; axe 11/11.
9. Visual verify milestone: pass with gaps; UIS-07 (ship_with_notes) + UIS-10 (ship) done; 40 layout checks, 11 axe pages; square-surface + no-motif regressions enforced.
**Coordination notes:** UI + channel data; no API/schema code changes. `.work.ui/` artifacts + `apps/web` code + `apps/api/config/deployments/*.json`; no protected files edited.
**Blockers:** none for the build; all ten SPECs are in `Review` pending operator approval.
**Next recommended:** approve the ten `Review` SPECs; close the new channels' content gaps; then `@ui-visual-verify milestone` + `@ui-accessibility-audit milestone`.

---

## Cross-framework action (@x-director)

**Date:** 2026-11-06
**Request:** "resolve all gaps"
**Frameworks involved:** .ai, .ai.ui (delegated to .ai; no ui-director run — the design rule was an operator decision, D-008)
**Classified framework bucket(s):** cross-framework (engineering + ui)
**Routing confidence:** high
**Preflight (frameworks installed):** .ai yes | .ai.ui yes | .ai.biz yes | .ai.soc yes (unused) | .ai.cto no | .ai.flutter no | .ai.mlt no
**Executed:**
1. `@ai-director` — R16 literal: `industries.cta.asset` (channel config) seeded by `apps/api/migrations/011_seed_asset_offers.sql`, profiles updated, `/v1/news/bundle` passthrough asserted in `test_bundle.py`; web resolves the card from `channel.cta.asset`. Decision D-009 supersedes D-007.
2. `@ai-director` (ui rule by operator decision D-008) — one secondary rung: the brief signup no longer renders where `cta.asset` is set; SPEC R16 amended; e2e asserts the rule on four channels.
3. `@ai-director` — plan traceability: M9 added to `.work/plans/full/20261105-full-plan.md` §19 (v1.2) with a traceability row; the waiver is now retired.
4. Re-verified: api 111 passed, web lint/type/check clean, migration 011 `applied: 1` then `applied: 0`, full Playwright 58 passed / 1 skipped / 1 failed.
**User correction:** none
**Coordination notes:** the design rule was taken natively (single-model) rather than routed to `@ui-director`; recorded so the routing is auditable.
**Blockers:** `layout.spec.ts:31` energy coverage balance fails on new content (330px vs 260) — not caused by M9 (ingestion at 16:03, after the 15:58 green run; energy renders neither card nor asset). Needs a separate layout decision.
**Next recommended:** `@code-implementation complete`, then `@session-control close commit` split in two (apps/, then `.work*`).

---

## Known residual risks

| Risk | Why it matters | Mitigation |
|------|----------------|------------|
| TLS reload not re-verified | the host rejected the first 443 config on duplicate session directives; the template is fixed, but `nginx -t`, reload and `certs --check` still need to pass | O9 is the first step next session |
| nginx config validated syntactically only | `nginx -t` passes but no request has gone through the real edge | `start.sh hosts` runs the same contract over HTTP once the host proxy is live |
| CI inventory gate unapproved | the step would run on the next PR before the owner signs off | listed as O10 |
| Brand string split | apex says **HeraldFox** (one word, owner 2026-11-09), channel footers still say System News | D-018 with a 2026-12-15 outcome date |
| Scheduler can park a channel | a run stuck in `queued`/`running` blocks that channel until a worker restart; orphan recovery runs only at start (`queue.py:42-63`, `repo.py:285-293`) | cadence verified 2026-11-09 (720 min, all 11 channels); sweep proposed in the M15 block |
| Emblem source PNG is 599 KB | `public/brand/heraldfox-emblem.png` is served raw wherever `next/image` is not used (footer/OG-less paths) | masthead + footer both use `next/image`; measured `naturalWidth=32` at render, so a resized variant is what ships |
| Favicon caching per origin | browsers cache `favicon.ico` per origin, so a re-derived icon needs a hard refresh on each of 11 subdomains | accept; re-check with a cache-busting query during verification |
| Tile colour `#0b1220` assumed | the derived `icon.png`/`apple-icon.png` are flattened on it; UI plan §5 decision 2 is still owner-open | measured corner is `srgb(11,18,32)`; re-derive if the owner picks another colour |
| Worker inherits the API healthcheck | `apps/api/Dockerfile.prd` defines a healthcheck on :8080 and the worker uses the same image without serving HTTP, so `docker compose ps` reports the worker `unhealthy` even when it is fine | disable the inherited check for the worker service (`healthcheck: {disable: true}`) — compose is a protected file, needs same-message approval |
| Empty env values | env-sync materialises `KEY=` for every unset key; an empty int broke the prd API import on 2026-11-10 | code guard added (blank non-string = default), **pending commit and rebuild**; the host is patched |
| Playwright output recompiles dev | `apps/web/test-results/` sits inside the bind-mounted `/app`; one write triggers a Next compile + "Fast Refresh had to perform a full reload", which can knock out a running test (pre-existing, gitignored) | clean `test-results/` before a suite run; run the gate suite against a **production** build in a throwaway container |
| `pnpm build` clobbers the dev `.next` | `.next` is the named volume `system-news-dev_web_next_v2` and the dev container's entrypoint is `pnpm dev`; a build inside it overwrites the running build (this happened 2026-11-09 and 404'd every asset until wiped) | never run `pnpm build` in the dev container — use `docker compose run --rm --no-deps -v system-news-dev_web_next_prod_v2:/app/.next web` |

- Single VPS SPOF (R4); volume restore drilled, prd deploy/rollback not drilled.
- Feed licensing/terms (U11) and Spanish coverage (R17) remain owner inputs.
- The UI has ten channels/skins, a verified editorial-conversion v2 build, an **Approved** direction with all ten SPECs **approved**, a passed a11y milestone audit, shipped S0 primitives, and photographic bands on all ten channels. Storybook, the P1 primitives (`Skeleton`, `Toc`) and the vision tier remain open.
- Channel coverage is uneven at the edges, not empty: the thinnest locale is digital-technology ES (16 items), then retail ES (24). All eleven channels use licensed photos; profiles are applied to dev, not prd; legal/terms review (U11) still applies.
- The cybersecurity channel uses a dark scheme; fill/border contrast of the new conversion fields was checked visually, but the matrix is not yet in `check-themes.mjs`.
- Photo licences are recorded per file (`apps/web/public/photos/credits.json`); four channels are CC BY/BY-SA and depend on the in-caption credit staying rendered (financial, cybersecurity, stem-cell, plus retail, energy, manufacturing).
- AI summaries are fail-open; some items are intentionally left without a
  summary when validation rejects output.
- CI is written but has not run on GitHub yet.
- prd stack is up on 169.58.4.85 with the data restored; TLS and a rollback drill remain.
- `k6` and Lighthouse budgets are scripts only; no prd measurement yet.
- E2E runs against a production build; run `pnpm build` before `pnpm test`.
- AI validation intentionally rejects some provider output; those items publish
  without a summary.
- **Brief promise ahead of the system:** the weekly brief copy promises a Monday email; delivery lands before production (owner-owned). Until it exists, capture is ahead of fulfilment.
- **Asset scope is US + EU only.** No Asia source coverage, no JP/KR/ZH translation, and the logistics rate index is not buildable (licensed data) - replaced by a port/customs digest per the feasibility doc.
- **Empty archive on purpose:** `/{industry}/briefs` renders an honest empty state until the first issue publishes.

---

## Next action

Session closed. The tree is committed and pushed. Next is the operator lane: deploy to prd
(`git pull`, `preflight`, `up`, `domains --write`, `nginx -t`, reload, `certs --check`,
`hosts`), with `FETCH_PACING=shadow` for the first week. Then **O9** TLS confirmation and
**O15** `SMTP_FROM`. Agent follow-ups when work resumes: read the next natural refresh for
D1–D5, and flip pacing to `enforce` after the shadow week.

## Cross-framework action (@x-director)

Lead generation remains integrated (ADR 013, FR-17): one primary CTA per page,
consent-first lead form, partner routing, DSAR export/erase, funnel events, and
lead dashboards/alerts. UI foundation and biz strategy docs remain in
`.work.ui/` and `.work.biz/`.

### 2026-11-05 — UI v2 via lead-generation reference intake

**Request:** "use x-director to improve the UI with the recently updated UI Agent OS Framework, using the lead-generation references/skills now available in 'ui' os" → "too many boxes, too many rounded corners... forms confusing... unbalanced columns".
**Frameworks involved:** `.ai`, `.ai.ui`
**Classified bucket(s):** cross-framework (ui primary; engineering for build/verify)
**Executed:**
1. `@ui-reference-intake scan/dna/synthesize` — `ellevest`, `hubspot`, `leadpages` → DNA docs + direction `editorial-conversion` (Approved 2026-11-05).
2. `@ui-component-build` (applied under operator's continue instruction) — open editorial layout, full-bleed bands, sharp corners, balanced CSS columns, per-channel CTA placement, filled forms.
3. Verification — production build; Playwright 57 passed / 1 skipped; `e2e/layout.spec.ts` 30 checks; 80 pages 200 + zero overflow; `pnpm lint/typecheck/check` green; token-lint 0 raw.
4. Operator approved the direction + bind package; composition tokens added to `tokens.json` (84, schema-valid); ten SPECs §13/§11 bound with `exampleIds: N/A` waiver; `SCREEN_REFERENCE_MAP.md` created; reference audit PASS.
5. `@ui-screen-spec review` run across all ten channels; 7 SPEC-vs-build mismatches amended in each §3/§4/§5/§8/§11/§12/§13; re-check PASS 10/10; all statuses `Review` (approval still operator’s).
6. Added `manufacturing`, `energy`, `retail`: profiles applied to dev, 45/45 sources verified, Forge/Grid/Market skins, three bound/reviewed SPECs; 57 e2e / 1 skipped; 80 pages 200 + no overflow.
7. Channel inventory is generated from the API (`docs/channel-inventory.md`, `bin/channels.sh`); `./bin/start.sh test` runs `--check` and fails on a stale list.
8. Visual fix after review: Sanctuary CTA opened (transparent, accent rule), skin-level hero/story radius+shadow removed, proof/conversion borders removed, health coverage moved to 2 balanced columns, Sentinel dark-scheme link/eyebrow contrast fixed; axe 11/11.
9. Visual verify milestone: pass with gaps; UIS-07 (ship_with_notes) + UIS-10 (ship) done; 40 layout checks, 11 axe pages; square-surface + no-motif regressions enforced.
**Coordination notes:** UI + channel data; no API/schema code changes. `.work.ui/` artifacts + `apps/web` code + `apps/api/config/deployments/*.json`; no protected files edited.
**Blockers:** none for the build; all ten SPECs are in `Review` pending operator approval.
**Next recommended:** approve the ten `Review` SPECs; close the new channels' content gaps; then `@ui-visual-verify milestone` + `@ui-accessibility-audit milestone`.

---

## Cross-framework action (@x-director)

**Date:** 2026-11-06
**Request:** "resolve all gaps"
**Frameworks involved:** .ai, .ai.ui (delegated to .ai; no ui-director run — the design rule was an operator decision, D-008)
**Classified framework bucket(s):** cross-framework (engineering + ui)
**Routing confidence:** high
**Preflight (frameworks installed):** .ai yes | .ai.ui yes | .ai.biz yes | .ai.soc yes (unused) | .ai.cto no | .ai.flutter no | .ai.mlt no
**Executed:**
1. `@ai-director` — R16 literal: `industries.cta.asset` (channel config) seeded by `apps/api/migrations/011_seed_asset_offers.sql`, profiles updated, `/v1/news/bundle` passthrough asserted in `test_bundle.py`; web resolves the card from `channel.cta.asset`. Decision D-009 supersedes D-007.
2. `@ai-director` (ui rule by operator decision D-008) — one secondary rung: the brief signup no longer renders where `cta.asset` is set; SPEC R16 amended; e2e asserts the rule on four channels.
3. `@ai-director` — plan traceability: M9 added to `.work/plans/full/20261105-full-plan.md` §19 (v1.2) with a traceability row; the waiver is now retired.
4. Re-verified: api 111 passed, web lint/type/check clean, migration 011 `applied: 1` then `applied: 0`, full Playwright 58 passed / 1 skipped / 1 failed.
**User correction:** none
**Coordination notes:** the design rule was taken natively (single-model) rather than routed to `@ui-director`; recorded so the routing is auditable.
**Blockers:** `layout.spec.ts:31` energy coverage balance fails on new content (330px vs 260) — not caused by M9 (ingestion at 16:03, after the 15:58 green run; energy renders neither card nor asset). Needs a separate layout decision.
**Next recommended:** `@code-implementation complete`, then `@session-control close commit` split in two (apps/, then `.work*`).

---

## Known residual risks

| Risk | Why it matters | Mitigation |
|------|----------------|------------|
| TLS reload not re-verified | the host rejected the first 443 config on duplicate session directives; the template is fixed, but `nginx -t`, reload and `certs --check` still need to pass | O9 is the first step next session |
| nginx config validated syntactically only | `nginx -t` passes but no request has gone through the real edge | `start.sh hosts` runs the same contract over HTTP once the host proxy is live |
| CI inventory gate unapproved | the step would run on the next PR before the owner signs off | listed as O10 |
| Brand string split | apex says **HeraldFox** (one word, owner 2026-11-09), channel footers still say System News | D-018 with a 2026-12-15 outcome date |
| Scheduler can park a channel | a run stuck in `queued`/`running` blocks that channel until a worker restart; orphan recovery runs only at start (`queue.py:42-63`, `repo.py:285-293`) | cadence verified 2026-11-09 (720 min, all 11 channels); sweep proposed in the M15 block |
| Emblem source PNG is 599 KB | `public/brand/heraldfox-emblem.png` is served raw wherever `next/image` is not used (footer/OG-less paths) | masthead + footer both use `next/image`; measured `naturalWidth=32` at render, so a resized variant is what ships |
| Favicon caching per origin | browsers cache `favicon.ico` per origin, so a re-derived icon needs a hard refresh on each of 11 subdomains | accept; re-check with a cache-busting query during verification |
| Tile colour `#0b1220` assumed | the derived `icon.png`/`apple-icon.png` are flattened on it; UI plan §5 decision 2 is still owner-open | measured corner is `srgb(11,18,32)`; re-derive if the owner picks another colour |
| Playwright output recompiles dev | `apps/web/test-results/` sits inside the bind-mounted `/app`; one write triggers a Next compile + "Fast Refresh had to perform a full reload", which can knock out a running test (pre-existing, gitignored) | clean `test-results/` before a suite run; run the gate suite against a **production** build in a throwaway container |
| `pnpm build` clobbers the dev `.next` | `.next` is the named volume `system-news-dev_web_next_v2` and the dev container's entrypoint is `pnpm dev`; a build inside it overwrites the running build (this happened 2026-11-09 and 404'd every asset until wiped) | never run `pnpm build` in the dev container — use `docker compose run --rm --no-deps -v system-news-dev_web_next_prod_v2:/app/.next web` |

- Single VPS SPOF (R4); volume restore drilled, prd deploy/rollback not drilled.
- Feed licensing/terms (U11) and Spanish coverage (R17) remain owner inputs.
- The UI has ten channels/skins, a verified editorial-conversion v2 build, an **Approved** direction with all ten SPECs **approved**, a passed a11y milestone audit, shipped S0 primitives, and photographic bands on all ten channels. Storybook, the P1 primitives (`Skeleton`, `Toc`) and the vision tier remain open.
- Channel coverage is uneven at the edges, not empty: the thinnest locale is digital-technology ES (16 items), then retail ES (24). All eleven channels use licensed photos; profiles are applied to dev, not prd; legal/terms review (U11) still applies.
- The cybersecurity channel uses a dark scheme; fill/border contrast of the new conversion fields was checked visually, but the matrix is not yet in `check-themes.mjs`.
- Photo licences are recorded per file (`apps/web/public/photos/credits.json`); four channels are CC BY/BY-SA and depend on the in-caption credit staying rendered (financial, cybersecurity, stem-cell, plus retail, energy, manufacturing).
- AI summaries are fail-open; some items are intentionally left without a
  summary when validation rejects output.
- CI is written but has not run on GitHub yet.
- prd stack is up on 169.58.4.85 with the data restored; TLS and a rollback drill remain.
- `k6` and Lighthouse budgets are scripts only; no prd measurement yet.
- E2E runs against a production build; run `pnpm build` before `pnpm test`.
- AI validation intentionally rejects some provider output; those items publish
  without a summary.
- **Brief promise ahead of the system:** the weekly brief copy promises a Monday email; delivery lands before production (owner-owned). Until it exists, capture is ahead of fulfilment.
- **Asset scope is US + EU only.** No Asia source coverage, no JP/KR/ZH translation, and the logistics rate index is not buildable (licensed data) - replaced by a port/customs digest per the feasibility doc.
- **Empty archive on purpose:** `/{industry}/briefs` renders an honest empty state until the first issue publishes.

---

## Next action

M15–M20 are **complete**; M19 is pushed, M20 is **uncommitted**. Run
`@code-verify uncommitted` before committing. Owner lane: **O9** (production TLS on
`169.58.4.85`, also the prd half of M15-T6), **O15** (`SMTP_FROM` spelling), and the prd
migrations 017–020, which apply automatically on the next `up`. Agent follow-ups: the
D-trial read and one week of `FETCH_PACING=shadow` on prd.

## Cross-framework action (@x-director)

Lead generation remains integrated (ADR 013, FR-17): one primary CTA per page,
consent-first lead form, partner routing, DSAR export/erase, funnel events, and
lead dashboards/alerts. UI foundation and biz strategy docs remain in
`.work.ui/` and `.work.biz/`.

### 2026-11-05 — UI v2 via lead-generation reference intake

**Request:** "use x-director to improve the UI with the recently updated UI Agent OS Framework, using the lead-generation references/skills now available in 'ui' os" → "too many boxes, too many rounded corners... forms confusing... unbalanced columns".
**Frameworks involved:** `.ai`, `.ai.ui`
**Classified bucket(s):** cross-framework (ui primary; engineering for build/verify)
**Executed:**
1. `@ui-reference-intake scan/dna/synthesize` — `ellevest`, `hubspot`, `leadpages` → DNA docs + direction `editorial-conversion` (Approved 2026-11-05).
2. `@ui-component-build` (applied under operator's continue instruction) — open editorial layout, full-bleed bands, sharp corners, balanced CSS columns, per-channel CTA placement, filled forms.
3. Verification — production build; Playwright 57 passed / 1 skipped; `e2e/layout.spec.ts` 30 checks; 80 pages 200 + zero overflow; `pnpm lint/typecheck/check` green; token-lint 0 raw.
4. Operator approved the direction + bind package; composition tokens added to `tokens.json` (84, schema-valid); ten SPECs §13/§11 bound with `exampleIds: N/A` waiver; `SCREEN_REFERENCE_MAP.md` created; reference audit PASS.
5. `@ui-screen-spec review` run across all ten channels; 7 SPEC-vs-build mismatches amended in each §3/§4/§5/§8/§11/§12/§13; re-check PASS 10/10; all statuses `Review` (approval still operator’s).
6. Added `manufacturing`, `energy`, `retail`: profiles applied to dev, 45/45 sources verified, Forge/Grid/Market skins, three bound/reviewed SPECs; 57 e2e / 1 skipped; 80 pages 200 + no overflow.
7. Channel inventory is generated from the API (`docs/channel-inventory.md`, `bin/channels.sh`); `./bin/start.sh test` runs `--check` and fails on a stale list.
8. Visual fix after review: Sanctuary CTA opened (transparent, accent rule), skin-level hero/story radius+shadow removed, proof/conversion borders removed, health coverage moved to 2 balanced columns, Sentinel dark-scheme link/eyebrow contrast fixed; axe 11/11.
9. Visual verify milestone: pass with gaps; UIS-07 (ship_with_notes) + UIS-10 (ship) done; 40 layout checks, 11 axe pages; square-surface + no-motif regressions enforced.
**Coordination notes:** UI + channel data; no API/schema code changes. `.work.ui/` artifacts + `apps/web` code + `apps/api/config/deployments/*.json`; no protected files edited.
**Blockers:** none for the build; all ten SPECs are in `Review` pending operator approval.
**Next recommended:** approve the ten `Review` SPECs; close the new channels' content gaps; then `@ui-visual-verify milestone` + `@ui-accessibility-audit milestone`.

---

## Cross-framework action (@x-director)

**Date:** 2026-11-06
**Request:** "resolve all gaps"
**Frameworks involved:** .ai, .ai.ui (delegated to .ai; no ui-director run — the design rule was an operator decision, D-008)
**Classified framework bucket(s):** cross-framework (engineering + ui)
**Routing confidence:** high
**Preflight (frameworks installed):** .ai yes | .ai.ui yes | .ai.biz yes | .ai.soc yes (unused) | .ai.cto no | .ai.flutter no | .ai.mlt no
**Executed:**
1. `@ai-director` — R16 literal: `industries.cta.asset` (channel config) seeded by `apps/api/migrations/011_seed_asset_offers.sql`, profiles updated, `/v1/news/bundle` passthrough asserted in `test_bundle.py`; web resolves the card from `channel.cta.asset`. Decision D-009 supersedes D-007.
2. `@ai-director` (ui rule by operator decision D-008) — one secondary rung: the brief signup no longer renders where `cta.asset` is set; SPEC R16 amended; e2e asserts the rule on four channels.
3. `@ai-director` — plan traceability: M9 added to `.work/plans/full/20261105-full-plan.md` §19 (v1.2) with a traceability row; the waiver is now retired.
4. Re-verified: api 111 passed, web lint/type/check clean, migration 011 `applied: 1` then `applied: 0`, full Playwright 58 passed / 1 skipped / 1 failed.
**User correction:** none
**Coordination notes:** the design rule was taken natively (single-model) rather than routed to `@ui-director`; recorded so the routing is auditable.
**Blockers:** `layout.spec.ts:31` energy coverage balance fails on new content (330px vs 260) — not caused by M9 (ingestion at 16:03, after the 15:58 green run; energy renders neither card nor asset). Needs a separate layout decision.
**Next recommended:** `@code-implementation complete`, then `@session-control close commit` split in two (apps/, then `.work*`).

---

## Known residual risks

| Risk | Why it matters | Mitigation |
|------|----------------|------------|
| TLS reload not re-verified | the host rejected the first 443 config on duplicate session directives; the template is fixed, but `nginx -t`, reload and `certs --check` still need to pass | O9 is the first step next session |
| nginx config validated syntactically only | `nginx -t` passes but no request has gone through the real edge | `start.sh hosts` runs the same contract over HTTP once the host proxy is live |
| CI inventory gate unapproved | the step would run on the next PR before the owner signs off | listed as O10 |
| Brand string split | apex says **HeraldFox** (one word, owner 2026-11-09), channel footers still say System News | D-018 with a 2026-12-15 outcome date |
| Scheduler can park a channel | a run stuck in `queued`/`running` blocks that channel until a worker restart; orphan recovery runs only at start (`queue.py:42-63`, `repo.py:285-293`) | cadence verified 2026-11-09 (720 min, all 11 channels); sweep proposed in the M15 block |
| Emblem source PNG is 599 KB | `public/brand/heraldfox-emblem.png` is served raw wherever `next/image` is not used (footer/OG-less paths) | masthead + footer both use `next/image`; measured `naturalWidth=32` at render, so a resized variant is what ships |
| Favicon caching per origin | browsers cache `favicon.ico` per origin, so a re-derived icon needs a hard refresh on each of 11 subdomains | accept; re-check with a cache-busting query during verification |
| Tile colour `#0b1220` assumed | the derived `icon.png`/`apple-icon.png` are flattened on it; UI plan §5 decision 2 is still owner-open | measured corner is `srgb(11,18,32)`; re-derive if the owner picks another colour |
| Playwright output recompiles dev | `apps/web/test-results/` sits inside the bind-mounted `/app`; one write triggers a Next compile + "Fast Refresh had to perform a full reload", which can knock out a running test (pre-existing, gitignored) | clean `test-results/` before a suite run; run the gate suite against a **production** build in a throwaway container |
| `pnpm build` clobbers the dev `.next` | `.next` is the named volume `system-news-dev_web_next_v2` and the dev container's entrypoint is `pnpm dev`; a build inside it overwrites the running build (this happened 2026-11-09 and 404'd every asset until wiped) | never run `pnpm build` in the dev container — use `docker compose run --rm --no-deps -v system-news-dev_web_next_prod_v2:/app/.next web` |

- Single VPS SPOF (R4); volume restore drilled, prd deploy/rollback not drilled.
- Feed licensing/terms (U11) and Spanish coverage (R17) remain owner inputs.
- The UI has ten channels/skins, a verified editorial-conversion v2 build, an **Approved** direction with all ten SPECs **approved**, a passed a11y milestone audit, shipped S0 primitives, and photographic bands on all ten channels. Storybook, the P1 primitives (`Skeleton`, `Toc`) and the vision tier remain open.
- Channel coverage is uneven at the edges, not empty: the thinnest locale is digital-technology ES (16 items), then retail ES (24). All eleven channels use licensed photos; profiles are applied to dev, not prd; legal/terms review (U11) still applies.
- The cybersecurity channel uses a dark scheme; fill/border contrast of the new conversion fields was checked visually, but the matrix is not yet in `check-themes.mjs`.
- Photo licences are recorded per file (`apps/web/public/photos/credits.json`); four channels are CC BY/BY-SA and depend on the in-caption credit staying rendered (financial, cybersecurity, stem-cell, plus retail, energy, manufacturing).
- AI summaries are fail-open; some items are intentionally left without a
  summary when validation rejects output.
- CI is written but has not run on GitHub yet.
- prd stack is up on 169.58.4.85 with the data restored; TLS and a rollback drill remain.
- `k6` and Lighthouse budgets are scripts only; no prd measurement yet.
- E2E runs against a production build; run `pnpm build` before `pnpm test`.
- AI validation intentionally rejects some provider output; those items publish
  without a summary.
- **Brief promise ahead of the system:** the weekly brief copy promises a Monday email; delivery lands before production (owner-owned). Until it exists, capture is ahead of fulfilment.
- **Asset scope is US + EU only.** No Asia source coverage, no JP/KR/ZH translation, and the logistics rate index is not buildable (licensed data) - replaced by a port/customs digest per the feasibility doc.
- **Empty archive on purpose:** `/{industry}/briefs` renders an honest empty state until the first issue publishes.

---

## Next action

M15–M18 are **complete**; the tree is verified but **uncommitted**. Run
`@code-verify uncommitted` before any commit. Owner lane: **O9** (production TLS on
`169.58.4.85`, also the prd half of M15-T6) and **O15** (`SMTP_FROM` spelling).
Agent follow-ups: read the next natural refresh for D1–D5 (no forced reset, decision 3)
and run one week of `FETCH_PACING=shadow` on prd.

## Cross-framework action (@x-director)

Lead generation remains integrated (ADR 013, FR-17): one primary CTA per page,
consent-first lead form, partner routing, DSAR export/erase, funnel events, and
lead dashboards/alerts. UI foundation and biz strategy docs remain in
`.work.ui/` and `.work.biz/`.

### 2026-11-05 — UI v2 via lead-generation reference intake

**Request:** "use x-director to improve the UI with the recently updated UI Agent OS Framework, using the lead-generation references/skills now available in 'ui' os" → "too many boxes, too many rounded corners... forms confusing... unbalanced columns".
**Frameworks involved:** `.ai`, `.ai.ui`
**Classified bucket(s):** cross-framework (ui primary; engineering for build/verify)
**Executed:**
1. `@ui-reference-intake scan/dna/synthesize` — `ellevest`, `hubspot`, `leadpages` → DNA docs + direction `editorial-conversion` (Approved 2026-11-05).
2. `@ui-component-build` (applied under operator's continue instruction) — open editorial layout, full-bleed bands, sharp corners, balanced CSS columns, per-channel CTA placement, filled forms.
3. Verification — production build; Playwright 57 passed / 1 skipped; `e2e/layout.spec.ts` 30 checks; 80 pages 200 + zero overflow; `pnpm lint/typecheck/check` green; token-lint 0 raw.
4. Operator approved the direction + bind package; composition tokens added to `tokens.json` (84, schema-valid); ten SPECs §13/§11 bound with `exampleIds: N/A` waiver; `SCREEN_REFERENCE_MAP.md` created; reference audit PASS.
5. `@ui-screen-spec review` run across all ten channels; 7 SPEC-vs-build mismatches amended in each §3/§4/§5/§8/§11/§12/§13; re-check PASS 10/10; all statuses `Review` (approval still operator’s).
6. Added `manufacturing`, `energy`, `retail`: profiles applied to dev, 45/45 sources verified, Forge/Grid/Market skins, three bound/reviewed SPECs; 57 e2e / 1 skipped; 80 pages 200 + no overflow.
7. Channel inventory is generated from the API (`docs/channel-inventory.md`, `bin/channels.sh`); `./bin/start.sh test` runs `--check` and fails on a stale list.
8. Visual fix after review: Sanctuary CTA opened (transparent, accent rule), skin-level hero/story radius+shadow removed, proof/conversion borders removed, health coverage moved to 2 balanced columns, Sentinel dark-scheme link/eyebrow contrast fixed; axe 11/11.
9. Visual verify milestone: pass with gaps; UIS-07 (ship_with_notes) + UIS-10 (ship) done; 40 layout checks, 11 axe pages; square-surface + no-motif regressions enforced.
**Coordination notes:** UI + channel data; no API/schema code changes. `.work.ui/` artifacts + `apps/web` code + `apps/api/config/deployments/*.json`; no protected files edited.
**Blockers:** none for the build; all ten SPECs are in `Review` pending operator approval.
**Next recommended:** approve the ten `Review` SPECs; close the new channels' content gaps; then `@ui-visual-verify milestone` + `@ui-accessibility-audit milestone`.

---

## Cross-framework action (@x-director)

**Date:** 2026-11-06
**Request:** "resolve all gaps"
**Frameworks involved:** .ai, .ai.ui (delegated to .ai; no ui-director run — the design rule was an operator decision, D-008)
**Classified framework bucket(s):** cross-framework (engineering + ui)
**Routing confidence:** high
**Preflight (frameworks installed):** .ai yes | .ai.ui yes | .ai.biz yes | .ai.soc yes (unused) | .ai.cto no | .ai.flutter no | .ai.mlt no
**Executed:**
1. `@ai-director` — R16 literal: `industries.cta.asset` (channel config) seeded by `apps/api/migrations/011_seed_asset_offers.sql`, profiles updated, `/v1/news/bundle` passthrough asserted in `test_bundle.py`; web resolves the card from `channel.cta.asset`. Decision D-009 supersedes D-007.
2. `@ai-director` (ui rule by operator decision D-008) — one secondary rung: the brief signup no longer renders where `cta.asset` is set; SPEC R16 amended; e2e asserts the rule on four channels.
3. `@ai-director` — plan traceability: M9 added to `.work/plans/full/20261105-full-plan.md` §19 (v1.2) with a traceability row; the waiver is now retired.
4. Re-verified: api 111 passed, web lint/type/check clean, migration 011 `applied: 1` then `applied: 0`, full Playwright 58 passed / 1 skipped / 1 failed.
**User correction:** none
**Coordination notes:** the design rule was taken natively (single-model) rather than routed to `@ui-director`; recorded so the routing is auditable.
**Blockers:** `layout.spec.ts:31` energy coverage balance fails on new content (330px vs 260) — not caused by M9 (ingestion at 16:03, after the 15:58 green run; energy renders neither card nor asset). Needs a separate layout decision.
**Next recommended:** `@code-implementation complete`, then `@session-control close commit` split in two (apps/, then `.work*`).

---

## Known residual risks

| Risk | Why it matters | Mitigation |
|------|----------------|------------|
| TLS reload not re-verified | the host rejected the first 443 config on duplicate session directives; the template is fixed, but `nginx -t`, reload and `certs --check` still need to pass | O9 is the first step next session |
| nginx config validated syntactically only | `nginx -t` passes but no request has gone through the real edge | `start.sh hosts` runs the same contract over HTTP once the host proxy is live |
| CI inventory gate unapproved | the step would run on the next PR before the owner signs off | listed as O10 |
| Brand string split | apex says **HeraldFox** (one word, owner 2026-11-09), channel footers still say System News | D-018 with a 2026-12-15 outcome date |
| Scheduler can park a channel | a run stuck in `queued`/`running` blocks that channel until a worker restart; orphan recovery runs only at start (`queue.py:42-63`, `repo.py:285-293`) | cadence verified 2026-11-09 (720 min, all 11 channels); sweep proposed in the M15 block |
| Emblem source PNG is 599 KB | `public/brand/heraldfox-emblem.png` is served raw wherever `next/image` is not used (footer/OG-less paths) | masthead + footer both use `next/image`; measured `naturalWidth=32` at render, so a resized variant is what ships |
| Favicon caching per origin | browsers cache `favicon.ico` per origin, so a re-derived icon needs a hard refresh on each of 11 subdomains | accept; re-check with a cache-busting query during verification |
| Tile colour `#0b1220` assumed | the derived `icon.png`/`apple-icon.png` are flattened on it; UI plan §5 decision 2 is still owner-open | measured corner is `srgb(11,18,32)`; re-derive if the owner picks another colour |
| Playwright output recompiles dev | `apps/web/test-results/` sits inside the bind-mounted `/app`; one write triggers a Next compile + "Fast Refresh had to perform a full reload", which can knock out a running test (pre-existing, gitignored) | clean `test-results/` before a suite run; run the gate suite against a **production** build in a throwaway container |
| `pnpm build` clobbers the dev `.next` | `.next` is the named volume `system-news-dev_web_next_v2` and the dev container's entrypoint is `pnpm dev`; a build inside it overwrites the running build (this happened 2026-11-09 and 404'd every asset until wiped) | never run `pnpm build` in the dev container — use `docker compose run --rm --no-deps -v system-news-dev_web_next_prod_v2:/app/.next web` |

- Single VPS SPOF (R4); volume restore drilled, prd deploy/rollback not drilled.
- Feed licensing/terms (U11) and Spanish coverage (R17) remain owner inputs.
- The UI has ten channels/skins, a verified editorial-conversion v2 build, an **Approved** direction with all ten SPECs **approved**, a passed a11y milestone audit, shipped S0 primitives, and photographic bands on all ten channels. Storybook, the P1 primitives (`Skeleton`, `Toc`) and the vision tier remain open.
- Channel coverage is uneven at the edges, not empty: the thinnest locale is digital-technology ES (16 items), then retail ES (24). All eleven channels use licensed photos; profiles are applied to dev, not prd; legal/terms review (U11) still applies.
- The cybersecurity channel uses a dark scheme; fill/border contrast of the new conversion fields was checked visually, but the matrix is not yet in `check-themes.mjs`.
- Photo licences are recorded per file (`apps/web/public/photos/credits.json`); four channels are CC BY/BY-SA and depend on the in-caption credit staying rendered (financial, cybersecurity, stem-cell, plus retail, energy, manufacturing).
- AI summaries are fail-open; some items are intentionally left without a
  summary when validation rejects output.
- CI is written but has not run on GitHub yet.
- prd stack is up on 169.58.4.85 with the data restored; TLS and a rollback drill remain.
- `k6` and Lighthouse budgets are scripts only; no prd measurement yet.
- E2E runs against a production build; run `pnpm build` before `pnpm test`.
- AI validation intentionally rejects some provider output; those items publish
  without a summary.
- **Brief promise ahead of the system:** the weekly brief copy promises a Monday email; delivery lands before production (owner-owned). Until it exists, capture is ahead of fulfilment.
- **Asset scope is US + EU only.** No Asia source coverage, no JP/KR/ZH translation, and the logistics rate index is not buildable (licensed data) - replaced by a port/customs digest per the feasibility doc.
- **Empty archive on purpose:** `/{industry}/briefs` renders an honest empty state until the first issue publishes.

---

## Next action

M15, M16 and M17 are **complete**; the tree is verified but **uncommitted**. Run
`@code-verify uncommitted` before any commit. Owner lane: **O9** (production TLS on
`169.58.4.85`, also the prd half of M15-T6), **O15** (`SMTP_FROM` spelling), **O17**
(confirm the two added primary feeds). Agent follow-ups: read the next natural refresh for
D1–D5 (no forced reset, decision 3) and run one week of `FETCH_PACING=shadow` on prd.

## Cross-framework action (@x-director)

Lead generation remains integrated (ADR 013, FR-17): one primary CTA per page,
consent-first lead form, partner routing, DSAR export/erase, funnel events, and
lead dashboards/alerts. UI foundation and biz strategy docs remain in
`.work.ui/` and `.work.biz/`.

### 2026-11-05 — UI v2 via lead-generation reference intake

**Request:** "use x-director to improve the UI with the recently updated UI Agent OS Framework, using the lead-generation references/skills now available in 'ui' os" → "too many boxes, too many rounded corners... forms confusing... unbalanced columns".
**Frameworks involved:** `.ai`, `.ai.ui`
**Classified bucket(s):** cross-framework (ui primary; engineering for build/verify)
**Executed:**
1. `@ui-reference-intake scan/dna/synthesize` — `ellevest`, `hubspot`, `leadpages` → DNA docs + direction `editorial-conversion` (Approved 2026-11-05).
2. `@ui-component-build` (applied under operator's continue instruction) — open editorial layout, full-bleed bands, sharp corners, balanced CSS columns, per-channel CTA placement, filled forms.
3. Verification — production build; Playwright 57 passed / 1 skipped; `e2e/layout.spec.ts` 30 checks; 80 pages 200 + zero overflow; `pnpm lint/typecheck/check` green; token-lint 0 raw.
4. Operator approved the direction + bind package; composition tokens added to `tokens.json` (84, schema-valid); ten SPECs §13/§11 bound with `exampleIds: N/A` waiver; `SCREEN_REFERENCE_MAP.md` created; reference audit PASS.
5. `@ui-screen-spec review` run across all ten channels; 7 SPEC-vs-build mismatches amended in each §3/§4/§5/§8/§11/§12/§13; re-check PASS 10/10; all statuses `Review` (approval still operator’s).
6. Added `manufacturing`, `energy`, `retail`: profiles applied to dev, 45/45 sources verified, Forge/Grid/Market skins, three bound/reviewed SPECs; 57 e2e / 1 skipped; 80 pages 200 + no overflow.
7. Channel inventory is generated from the API (`docs/channel-inventory.md`, `bin/channels.sh`); `./bin/start.sh test` runs `--check` and fails on a stale list.
8. Visual fix after review: Sanctuary CTA opened (transparent, accent rule), skin-level hero/story radius+shadow removed, proof/conversion borders removed, health coverage moved to 2 balanced columns, Sentinel dark-scheme link/eyebrow contrast fixed; axe 11/11.
9. Visual verify milestone: pass with gaps; UIS-07 (ship_with_notes) + UIS-10 (ship) done; 40 layout checks, 11 axe pages; square-surface + no-motif regressions enforced.
**Coordination notes:** UI + channel data; no API/schema code changes. `.work.ui/` artifacts + `apps/web` code + `apps/api/config/deployments/*.json`; no protected files edited.
**Blockers:** none for the build; all ten SPECs are in `Review` pending operator approval.
**Next recommended:** approve the ten `Review` SPECs; close the new channels' content gaps; then `@ui-visual-verify milestone` + `@ui-accessibility-audit milestone`.

---

## Cross-framework action (@x-director)

**Date:** 2026-11-06
**Request:** "resolve all gaps"
**Frameworks involved:** .ai, .ai.ui (delegated to .ai; no ui-director run — the design rule was an operator decision, D-008)
**Classified framework bucket(s):** cross-framework (engineering + ui)
**Routing confidence:** high
**Preflight (frameworks installed):** .ai yes | .ai.ui yes | .ai.biz yes | .ai.soc yes (unused) | .ai.cto no | .ai.flutter no | .ai.mlt no
**Executed:**
1. `@ai-director` — R16 literal: `industries.cta.asset` (channel config) seeded by `apps/api/migrations/011_seed_asset_offers.sql`, profiles updated, `/v1/news/bundle` passthrough asserted in `test_bundle.py`; web resolves the card from `channel.cta.asset`. Decision D-009 supersedes D-007.
2. `@ai-director` (ui rule by operator decision D-008) — one secondary rung: the brief signup no longer renders where `cta.asset` is set; SPEC R16 amended; e2e asserts the rule on four channels.
3. `@ai-director` — plan traceability: M9 added to `.work/plans/full/20261105-full-plan.md` §19 (v1.2) with a traceability row; the waiver is now retired.
4. Re-verified: api 111 passed, web lint/type/check clean, migration 011 `applied: 1` then `applied: 0`, full Playwright 58 passed / 1 skipped / 1 failed.
**User correction:** none
**Coordination notes:** the design rule was taken natively (single-model) rather than routed to `@ui-director`; recorded so the routing is auditable.
**Blockers:** `layout.spec.ts:31` energy coverage balance fails on new content (330px vs 260) — not caused by M9 (ingestion at 16:03, after the 15:58 green run; energy renders neither card nor asset). Needs a separate layout decision.
**Next recommended:** `@code-implementation complete`, then `@session-control close commit` split in two (apps/, then `.work*`).

---

## Known residual risks

| Risk | Why it matters | Mitigation |
|------|----------------|------------|
| TLS reload not re-verified | the host rejected the first 443 config on duplicate session directives; the template is fixed, but `nginx -t`, reload and `certs --check` still need to pass | O9 is the first step next session |
| nginx config validated syntactically only | `nginx -t` passes but no request has gone through the real edge | `start.sh hosts` runs the same contract over HTTP once the host proxy is live |
| CI inventory gate unapproved | the step would run on the next PR before the owner signs off | listed as O10 |
| Brand string split | apex says **HeraldFox** (one word, owner 2026-11-09), channel footers still say System News | D-018 with a 2026-12-15 outcome date |
| Scheduler can park a channel | a run stuck in `queued`/`running` blocks that channel until a worker restart; orphan recovery runs only at start (`queue.py:42-63`, `repo.py:285-293`) | cadence verified 2026-11-09 (720 min, all 11 channels); sweep proposed in the M15 block |
| Emblem source PNG is 599 KB | `public/brand/heraldfox-emblem.png` is served raw wherever `next/image` is not used (footer/OG-less paths) | masthead + footer both use `next/image`; measured `naturalWidth=32` at render, so a resized variant is what ships |
| Favicon caching per origin | browsers cache `favicon.ico` per origin, so a re-derived icon needs a hard refresh on each of 11 subdomains | accept; re-check with a cache-busting query during verification |
| Tile colour `#0b1220` assumed | the derived `icon.png`/`apple-icon.png` are flattened on it; UI plan §5 decision 2 is still owner-open | measured corner is `srgb(11,18,32)`; re-derive if the owner picks another colour |
| Playwright output recompiles dev | `apps/web/test-results/` sits inside the bind-mounted `/app`; one write triggers a Next compile + "Fast Refresh had to perform a full reload", which can knock out a running test (pre-existing, gitignored) | clean `test-results/` before a suite run; run the gate suite against a **production** build in a throwaway container |
| `pnpm build` clobbers the dev `.next` | `.next` is the named volume `system-news-dev_web_next_v2` and the dev container's entrypoint is `pnpm dev`; a build inside it overwrites the running build (this happened 2026-11-09 and 404'd every asset until wiped) | never run `pnpm build` in the dev container — use `docker compose run --rm --no-deps -v system-news-dev_web_next_prod_v2:/app/.next web` |

- Single VPS SPOF (R4); volume restore drilled, prd deploy/rollback not drilled.
- Feed licensing/terms (U11) and Spanish coverage (R17) remain owner inputs.
- The UI has ten channels/skins, a verified editorial-conversion v2 build, an **Approved** direction with all ten SPECs **approved**, a passed a11y milestone audit, shipped S0 primitives, and photographic bands on all ten channels. Storybook, the P1 primitives (`Skeleton`, `Toc`) and the vision tier remain open.
- Channel coverage is uneven at the edges, not empty: the thinnest locale is digital-technology ES (16 items), then retail ES (24). All eleven channels use licensed photos; profiles are applied to dev, not prd; legal/terms review (U11) still applies.
- The cybersecurity channel uses a dark scheme; fill/border contrast of the new conversion fields was checked visually, but the matrix is not yet in `check-themes.mjs`.
- Photo licences are recorded per file (`apps/web/public/photos/credits.json`); four channels are CC BY/BY-SA and depend on the in-caption credit staying rendered (financial, cybersecurity, stem-cell, plus retail, energy, manufacturing).
- AI summaries are fail-open; some items are intentionally left without a
  summary when validation rejects output.
- CI is written but has not run on GitHub yet.
- prd stack is up on 169.58.4.85 with the data restored; TLS and a rollback drill remain.
- `k6` and Lighthouse budgets are scripts only; no prd measurement yet.
- E2E runs against a production build; run `pnpm build` before `pnpm test`.
- AI validation intentionally rejects some provider output; those items publish
  without a summary.
- **Brief promise ahead of the system:** the weekly brief copy promises a Monday email; delivery lands before production (owner-owned). Until it exists, capture is ahead of fulfilment.
- **Asset scope is US + EU only.** No Asia source coverage, no JP/KR/ZH translation, and the logistics rate index is not buildable (licensed data) - replaced by a port/customs digest per the feasibility doc.
- **Empty archive on purpose:** `/{industry}/briefs` renders an honest empty state until the first issue publishes.

---

## Next action

M15 and M16 are **complete**; the C+D tree is verified but **uncommitted**. Run
`@code-verify uncommitted` before any commit. Then the owner lane: **O9** (production TLS on
`169.58.4.85`, also the prd half of M15-T6), **O15** (`SMTP_FROM` spelling), **O16**
(`BOT_*`/`FETCH_*` in `.env.example`). Agent follow-ups: read the next natural refresh for
D1–D5 (no forced reset, decision 3), the availability gate (done 2026-11-10),
and run one week of `FETCH_PACING=shadow` on prd.

## Cross-framework action (@x-director)

**Date:** 2026-11-06
**Request:** "all approved - any questions you answer them with your recommendations - verify the uncomitted code, provide professional/valuable improvements to the system, make sure all is ready, completed, operational."
**Frameworks involved:** .ai, .ai.ui, .ai.biz
**Classified bucket(s):** engineering + ui + business (cross-framework)
**Executed:**
1. Verified the offer pipeline: 139 API tests, ruff/format/mypy, web lint/type/check, production build, and 6 admin Playwright tests.
2. UI: added the Offers tab (list, expand rows, build now, reviewer-gated publish/unpublish) and the public reference archive/detail pages, with EN/ES copy and e2e coverage.
3. Engineering hardening: invalid offer UUIDs return 404, source records are marked untrusted in the AI prompt, and the offer-inventory check now runs inside `./bin/start.sh test`.
4. Business: wrote the AI product catalog, recorded D-015 (one jurisdiction-tagged dataset, not one calendar per country), and updated the biz NEXT/UNKNOWNS/HANDOFF.
**Coordination notes:** the Offers tab consumes the admin API; publish is reviewer-gated and public pages only show published issues; no email path was added.
**Blockers:** named reviewers and email remain; EU/recall/energy adapters are not built.
**Next recommended:** review the drafts in the Offers tab, then choose the 7-Day Desk Brief or the public reference page as the next build.

---

## Cross-framework action (@x-director)

**Date:** 2026-11-09
**Request:** "fix everything" → acked as "proceed as recommended, fix everything"
**Frameworks involved:** .ai, .ai.ui
**Classified framework bucket(s):** cross-framework (engineering + ui)
**Routing confidence:** high
**Preflight (frameworks installed):** .ai yes | .ai.ui yes | .ai.biz yes | .ai.soc yes (framework source only — no `.work.soc/`) | .ai.cto no | .ai.flutter no | .ai.mlt no
**Executed:**
1. `@ai-director - "fix everything"` → full plan §19 M15 gained the missing `M15-T8` row (it was done 2026-11-09 but absent from the plan), G1 traceability moved to `M15-T1..T8`, plan version 1.5 → 1.6 with a changelog line.
2. `@ui-director - "fix everything"` → `.work.ui/plans/20261109-brand-assets.md`: status header records the wordmark decision as answered, the "not tracked by git yet" claim corrected, derivation block ported from `magick` (IM7, not installed) to `convert` (IM6 6.9.11) with `-fuzz 2%` on the lockup trim, §2 lockup size corrected to 1265 × 921.
3. Verified by execution: all six derivation commands ran clean in `tmp/` (removed after use) — emblem 700 × 700 transparent, tile 512 × 512, favicon 48/32/16, icon 512, apple 180 opaque. `touch-scope-verify` pass · `traceability-verify` 17/17 FR · `blast-radius` medium (docs only) → MOD-06 run → **merge_ok**.
**User correction:** none
**Coordination notes:** both directors' domains were executed natively in one model pass (single-model, as on 2026-11-06) after the operator acked the routing plan; no application code touched — three planning files only, all inside `.work/touch-scope`.
**Blockers:** §5 decision 2 (tile colour, assumed `#0b1220`) still owner-open; O9 still blocks the prd half of M15-T6.
**Next recommended:** `@code-implementation start` (M15-T1..T7)

---

## Cross-framework action (@x-director)

**Date:** 2026-11-10
**Request:** "previous session was interrupted, verify the uncomitted changes, resolve any issues and blockers and gaps, starting with the plans: `.work/plans/20261109-next-improvement.md`, `.work/plans/full/20261105-full-plan.md`, `.work.ui/plans/20261109-brand-assets.md`"
**Frameworks involved:** .ai, .ai.ui
**Classified bucket(s):** cross-framework (engineering + ui)
**Routing confidence:** high
**Preflight (frameworks installed):** .ai yes | .ai.ui yes | .ai.biz yes | .ai.soc yes (source only, no `.work.soc/`) | .ai.cto no | .ai.flutter no | .ai.mlt no
**Executed:**
1. Plan audit before code: the C+D work existed in the tree while NEXT listed C0–C8/D1–D10 as `pending`, the full plan had no milestone for it, the fetch-safety SPEC still said `Draft` and asked for a decision answered on 2026-11-09, and the brand-assets plan still described M15 as not started. All four corrected; full plan v1.8 gains **M16** plus a traceability row.
2. Verification of the uncommitted tree: api **209 tests** (ruff, format, mypy clean), web **lint/tsc/check** (579 keys, 11/11 contrast), production **build RC=0**, Playwright **124 passed / 0 failed / 5 skipped** on that build, `hosts` **14/14**, `verify-sources` **50/50, 0 warnings**.
3. Six defects found and fixed: retail feed parse error (bare `&` in a title — `normalize.py` now escapes bare ampersands outside CDATA, 3 new tests); financial left at 3 sources after Finextra's robots retirement (Federal Reserve press releases added, profile applied, 4/4); `ingest_host_cooldown_seconds` never reset (R9); admin Sources table did not render the new `last_error`/cooldown fields (R10, +2 catalog keys); article-404 home link was `href=""` on channel hosts; and the plan drift above.
4. MOD-06 rerun for the C+D code: boundaries 4, human review required, **merge_with_conditions** — conditions recorded in `.work/plans/NEXT.md`.
**User correction:** none
**Coordination notes:** UI portion (brand surfaces, admin Sources row, reader copy) was executed natively under the same single-model pass; `.work.ui/plans/20261109-brand-assets.md` and `HANDOFF_UI` were updated to match what shipped. No protected file was edited; `.env*` changes stay with the owner (O15, O16).
**Blockers:** O9 (production TLS), O15 (`SMTP_FROM`), O16 (`BOT_*`/`FETCH_*` in `.env.example`); agent follow-ups are the D-trial read, a real `verify-sources` exit code, and a prd shadow week for pacing.
**Next recommended:** `@code-verify last` on `c6ce202` after the push.
**Delivered:** `c6ce202` — 53 files, M15 + M16, pushed 2026-11-10 with owner approval.

---

## Cross-framework action (@x-director)

**Date:** 2026-11-10
**Request:** "forget about the Caddy-key drift, those keys must remain commented. IMPLEMENT ALL YOUR RECOMMENDATIONS TO INCREASE AVAILABILITY/ACCESSABIILTY/CONTENT-ACQUISITION FROM SOURCES, SHOULD YOU MAKE REQUESTS AS IF THE SYSTEM WAS A BROWSER OPERATED BY A HUMAN AS WELL?"
**Frameworks involved:** .ai, .ai.ui
**Classified bucket(s):** cross-framework (engineering + ui)
**Routing confidence:** high
**Preflight (frameworks installed):** .ai yes | .ai.ui yes | .ai.biz yes | .ai.soc source-only | .ai.cto no | .ai.flutter no | .ai.mlt no
**Executed:**
1. Caddy keys commented in `.env.example`, `.env.dev` and `.env.prd`; `env-sync verify` passes (the two lines were the only drift).
2. M17 built: migration 017 (permission + auth columns), `denied` outcome with a seven-day cooldown, 403-challenge detection, robots redirects validated per hop, permission snapshot (state/hash/date/delay) written by verify, per-source credentials and publisher-requested UA from env refs, availability floor in `verify-sources` (exits 1 below four healthy sources), admin Sources row, `/bot` allowlist block, CISA + SEC primary feeds.
3. Gates: api **218 passed**, web **583 keys**, build RC=0, Playwright **124/0/5**, `verify-sources` **52/52 rc=0**, migration re-run `applied: 0`.
4. Corrected a false claim carried since the C+D session: `verify-sources` always exited 1 on a failed source; the "exit 0" reading came from a piped command whose status was the pipe's. Fixed in five documents.
**User correction:** the owner asked whether the system should also present as a human-operated browser. Answer: no — implemented the legitimate alternative instead (per-source `User-Agent`/token from an env ref, publisher allowlisting on `/bot`). Reasoning recorded in the SPEC decisions.
**Coordination notes:** the UI half (admin permission/auth row, `/bot` allowlist copy) was executed natively in the same pass; `HANDOFF_UI` carries the note. `.env*` edits were explicitly requested in the same message.
**Blockers:** O17 (owner confirms the two added feeds); deploy needs the migration (automatic on start).
**Next recommended:** `@code-verify uncommitted`, then commit + push.

---

## Cross-framework action (@x-director)

**Date:** 2026-11-10
**Request:** "Build the whole thing, let's make this awesome!" (the acquisition funnel proposed after "how can we improve the ability to acquire better and more sources")
**Frameworks involved:** .ai, .ai.ui
**Classified bucket(s):** cross-framework (engineering + ui)
**Routing confidence:** high
**Preflight (frameworks installed):** .ai yes | .ai.ui yes | .ai.biz yes | .ai.soc source-only | .ai.cto no | .ai.flutter no | .ai.mlt no
**Executed:**
1. M18: migration 018 (licence, outreach, outbound counter + index), discovery service (`discover.py`) and `sources discover`/`report`/`health`/`outreach` with `bin/sources.sh`.
2. Outbound traffic: `GET /v1/outbound/{id}` counts one click and 302s; web `/go/{id}` proxies it; the article link and the e2e assertion moved with it; OpenAPI snapshot regenerated.
3. Licence register: profile field + admin row; Federal Reserve, CISA and SEC set to `public-domain`, the rest stay `unknown`.
4. Gates: api **222 passed**, web **584 keys**, build RC=0, full Playwright on the rebuilt bundle, real discovery on three feeds, 302/404/counter check against Postgres.
5. Docs: `docs/source-acquisition.md`, `docs/source-quality.md`, `docs/deployment-profile.md`, SPEC `.work/features/source-acquisition/20261110-SPEC.md`.
**User correction:** none. O17 answered (keep both primary feeds) and recorded.
**Coordination notes:** the UI half (admin licence row, `/go` link) was executed natively in the same pass. `/go` is the only place the product sends readers off-site; the redirect target comes from the stored canonical URL, never from a query parameter.
**Blockers:** none. Owner lane is O9 (TLS) and O15 (`SMTP_FROM`).
**Next recommended:** `@code-verify uncommitted`, then commit + push M17 + M18.

---

## Cross-framework action (@x-director)

**Date:** 2026-11-10
**Request:** "continue to implement all improvements on source acquisition"
**Frameworks involved:** .ai
**Classified bucket(s):** engineering
**Routing confidence:** high
**Preflight (frameworks installed):** .ai yes | .ai.ui yes (untouched) | .ai.biz yes | .ai.soc source-only | .ai.cto no | .ai.flutter no | .ai.mlt no
**Executed:**
1. M19 schema: `source_candidates` (unique feed URL, status, note, decision date) and `source_fetch_stats` (per source per day: attempts/ok/blocked/denied/items/duration).
2. Candidate flow: `discover --save`, `candidates list/decide`, profile snippet for an accepted row; a decided row is never reopened by re-discovery.
3. Similarity overlap: token Jaccard plus overlap coefficient, so a reworded headline counts; exact matches still land at 1.0.
4. Health: ingest writes the daily stat (wrapped so a stat failure cannot fail a fetch); `sources health` derives `success_rate_30d`/`avg_ms_30d` and reports `None` when there were no attempts.
5. `verify-sources` reports `robots_changed` when the stored hash differs; `sources export` prints OPML accepted by `discover`; `sources report` lists `missing_languages` per desk.
6. Verified: api **224 passed**, queue round-trip against dev, OPML round-trip test, migration re-run `applied: 0`.
**User correction:** none
**Coordination notes:** API-only iteration; no web build needed. The candidate queue is deliberately non-authoritative — the deployment profile remains the publishing record.
**Blockers:** none.
**Next recommended:** `@code-verify uncommitted`, then commit + push M19.

---

## Cross-framework action (@x-director)

**Date:** 2026-11-10
**Request:** "PROCEED TO IMPLEMENT ALL OF YOUR 7 RECOMMENDATIONS"
**Frameworks involved:** .ai, .ai.ui
**Classified bucket(s):** cross-framework (engineering + ui)
**Routing confidence:** high
**Preflight (frameworks installed):** .ai yes | .ai.ui yes | .ai.biz yes | .ai.soc source-only | .ai.cto no | .ai.flutter no | .ai.mlt no
**Executed:**
1. Deploy item: `3a2a8b2` is on `origin/main` (push had already landed). prd migrations/TLS were NOT run: they need host access and a certificate; the commands are in `docs/domains.md`, and migrations 017–020 apply on the next `up`.
2. Licence enforcement: `Candidate.headline_only`; proprietary sources store no excerpt and get no summary (R11).
3. Overlap: `pg_trgm` extension + trigram index; `overlap_share` in SQL with the token matcher as fallback (R12).
4. Traffic page: `traffic_token`, `GET /v1/traffic/{token}`, `/traffic/<token>`, `sources traffic --source` (R13).
5. Queue refresh (R14), value/retirement rules (R15), JSON Feed (R16).
6. Verified: api **233 passed**, web build RC=0, live pg_trgm 1.0/0.0, token page 200 on the built app, NIST candidate refreshed, health proposals empty.
**User correction:** none
**Coordination notes:** the traffic page is English-only by design (publisher-facing); the licence rule is the only change that alters stored content.
**Blockers:** prd deploy/TLS remains an owner action; M20 is uncommitted pending approval.
**Next recommended:** `@code-verify uncommitted`, then commit + push M20.
