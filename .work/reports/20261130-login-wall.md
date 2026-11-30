# Login wall label — concept notes

**Date:** 2026-11-30 · **AI-assisted:** yes

## AI change risk summary
- AI-assisted: yes
- Boundaries crossed: 2 — `apps/api` publishing read model, `apps/web` title label
- New cross-boundary deps: public card field `paywalled` (boolean). No new hop.
- Test isolation: ok — `pytest tests/unit/test_text_extract.py tests/contract/test_news.py`
- Human architectural review: optional — the operator asked for the fetch error and the title note in the same message. evidence: assumption
- Blast radius: a wrong `paywalled` bit labels a story as paywalled, or hides the label. Source text is unchanged and stays off public routes. A wrong login-wall match stores `failed` with a new error string; the next request retries (R17).

## Recommendation
merge_with_conditions — ship api and web together so the label has a field to read.

## Conditions if merge_with_conditions
- Must add tests: unit coverage of the login form, contract coverage of `paywalled`.
- Must split PR: no.

## Coupling audit summary
- Boundaries crossed: 2 — api, web
- New or tighter dependencies: web reads `paywalled` on the existing article card
- Shared persistence risks: reads `articles.source_text_error`; one writer (source-text fetch)
- Coupling score: low (evidence: assumption)
- Human architectural review: optional — same-message request covers both sides

## Recommendation
proceed_with_guards

## Guardrails if merging now
- Deploy api and web together.
- Do not return `source_text` on the public card.
