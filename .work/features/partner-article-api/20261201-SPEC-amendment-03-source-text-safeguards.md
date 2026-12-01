# Source-text safeguards and external summary pilot

Define the fetch and publication rules for the external summarizer pilot.
**Status:** Implemented and verified in dev (2026-12-01) · **Needs:** a live overlap check and production release.
**Base:** [Partner article API SPEC](20261130-SPEC.md) · [Approved pilot plan](../../plans/proposals/20261201-source-coverage-and-summaries.md)

## Binding changes

- **R23. Access walls.** Inspect article-level login and paywall signals before accepting visible or embedded text or requesting an AMP alternate. Strong markup or article-scoped structured data is sufficient to stop. A login or paywall in the article returns terminal `failed` with a specific reason and the public `paywalled` flag. A standalone header login is ordinary page chrome. An empty page without a confirmed access wall is an extraction failure. If an otherwise eligible AMP fetch is refused, preserve the refusal and its reason.
- **R24. Publisher cooldown.** For `429` and `503`, use a valid `Retry-After` delta or date as the earliest allowed retry. Keep the host cooldown through the publisher's interval even if local escalation limits or the article's queue deadline are shorter. A publisher response spends an attempt. A local pacing decision does not. The queue gives up at its existing age or attempt limit. An AMP deferral retains the original retry reason.
- **R25. Summary ownership.** Run the pilot with built-in generation disabled using `AI_ENABLED=false`. The external process uses configured sources and submits the existing summary, language, and revision fields. Public responses continue to carry attribution, the outbound publisher link, and the submitted summary where present. Source text remains private and temporary.
- **R26. Source measurement.** Aggregate whole-source article and fetch counters independently, including successful `304` polls. The read-only `sources snapshot --industry logistics --language es` command emits IDs, timestamps, status, source-text metadata, and cumulative outbound click counts for daily deltas. Eligibility and evidence outcomes are tallied by the external process.

## Traceability and tests

| Rule | Base coverage | Verification |
|---|---|---|
| R23 | Partner R14, R19–R22 | Extractor, source-text and public news tests for teasers, embedded text, alternate pages, and the public flag |
| R24 | Partner R14, R17 | Fixed-clock ledger tests and source-text contract tests for long waits and queue expiry |
| R25 | Partner R7–R10, R18 | Synthetic partner summary write-back and public read with provider calls disabled |
| R26 | Source acquisition R6 and R8 | PostgreSQL regression for join totals, `304`, empty sources, and the snapshot CLI |

## Security and operational limits

Keep robots checks, crawler identity, redirect validation, and the existing publisher-specific pacing boundary. The product displays a brief original snapshot with a direct link to the originating article. Candidate activation uses feed quality and live overlap checks. Track actual baseline counts before comparing outcomes.

## Next action

Use the [pilot plan](../../plans/proposals/20261201-source-coverage-and-summaries.md#pilot-and-acceptance) to establish the logistics baseline after release.
