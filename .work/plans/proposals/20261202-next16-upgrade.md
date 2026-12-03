# next 16 upgrade plan

**Status:** Implemented and verified locally on 16.4.6 (2026-12-02), not committed or deployed · **Needs:** owner's go-ahead to commit and push, then deploy.
**Why:** Next 15 security releases end 2027-01-31 (https://nextjs.org/support-policy). The 2026-12-15 security release names the 16.5.x line (https://nextjs.org/blog/upcoming-nextjs-security-release-december-2026).

## Target

| package | now | target |
|---|---|---|
| next | 15.5.29 | 16.5.0 to build and verify; the patched 16.5.x to deploy |
| eslint-config-next | 15.1.8 | same version as next |
| react, react-dom | 19.1.0 | 19.3.1 (react confirmed latest; confirm react-dom before install) |
| @types/react, @types/react-dom | 19.1.5 | latest 19.x |

Node 22, TypeScript 5.8.3 and ESLint 9.27.0 meet the minimums in the [upgrade guide](https://nextjs.org/docs/app/guides/upgrading/version-16).
The October React advisories name only `react-server-dom-*` packages, which this app does not list.

## What changes here

| change | effect on this repo |
|---|---|
| `middleware` becomes `proxy`, Node runtime only | rename `src/middleware.ts` to `src/proxy.ts` and its export. It carries channel routing, locale rewrites and security headers, so it is the main risk |
| `next lint` removed | `.eslintrc.json` to flat `eslint.config.mjs`; `lint` script to `eslint .`. `bin/start.sh:279` calls `pnpm lint` and stays |
| Turbopack builds by default | no `webpack` key in `next.config.ts`; verify the standalone output and `Dockerfile.prd` copies |
| smooth scroll no longer overridden on navigation | `globals.css:24` sets smooth scrolling: add `data-scroll-behavior="smooth"` to `<html>` in `src/app/layout.tsx` |
| image defaults (cache 4 h, quality 75 only, no size 16) | check `SkinScene`, `DevelopedBy`, `lobby/shell`; no `quality` prop found |
| `tsconfig.json`, `next-env.d.ts` | the build may rewrite them; review the diff, keep only what a fresh-checkout `tsc` needs |

Not found in `apps/web/src`: parallel route slots, `revalidateTag`, a `webpack` config.

## Iteration

| id | task | files | done when |
|---|---|---|---|
| N0 | baseline on 15.5.29 in a throwaway compose project (own `COMPOSE_PROJECT_NAME`, fresh volumes): full Playwright and axe | none | results recorded, existing failures listed |
| N1 | bump packages inside the web container | `apps/web/package.json`, `apps/web/pnpm-lock.yaml` | install clean |
| N2 | proxy rename (codemod or by hand) | `apps/web/src/middleware.ts` to `apps/web/src/proxy.ts` | channel matrix passes |
| N3 | ESLint flat config | `apps/web/eslint.config.mjs`, `apps/web/.eslintrc.json` (delete), `apps/web/package.json` | `pnpm lint` clean without weakening rules |
| N4 | scroll attribute and generated config | `apps/web/src/app/layout.tsx`, `apps/web/tsconfig.json`, `apps/web/next-env.d.ts` | `tsc --noEmit` passes on a fresh checkout |
| N5 | verify | none | below |
| N6 | repin to the 2026-12-15 patch, rerun N5, deploy | `apps/web/package.json`, `apps/web/pnpm-lock.yaml` | production checks pass |

## Verification (N5)

- `pnpm lint`, `pnpm exec tsc --noEmit`, `pnpm check`, full Playwright and axe, compared with N0.
- production image build; every one of the 12 production channels by `Host` header on a stack with all profiles applied: `/`, `/es`, about, contact, feed, one article, `/admin` redirect, `/api/proxy`.
- security headers present on rewrites and redirects; locale cookie and `accept-language` redirects.
- web container holds no secret variables.

## Deploy and rollback

Deploy with `./bin/start.sh --env prd up` after `git pull`. Rollback: revert the upgrade commit and run the same command; no migration or data change is involved. `SECRET_KEY` is not touched.

## Risks and unknowns

- whether 15.x gets fixes on 2026-12-15: the announcement does not say.
- the patched 16.5.x number is unpublished.
- `Dockerfile.*` install with `--no-frozen-lockfile` and an unpinned pnpm: builds can drift. Changing it is outside this plan.
- MOD-06 is required before merge.

## Results (2026-12-02)

- Installed `next` and `eslint-config-next` **16.4.6**, not 16.5.0: pnpm's minimum release age rejected 16.5.0, published that day, and the guard was not bypassed. `react`/`react-dom` 19.3.1, types 19.3.3 / 19.3.0.
- Beyond the table: `LocaleSwitch.tsx` and `AdminConsole.tsx` changed to satisfy two new React hook lint rules; comments in `lib/hosts.ts` and one line in `docs/customization.md` renamed to proxy. `next-env.d.ts` is unchanged in the diff; `next dev` rewrites it, so do not commit that rewrite.
- `eslint .`, `tsc --noEmit` and the catalog and theme checks (12 channels) pass; `tsc` also passes on a copy without `.next`. Production image builds.

| browser and axe suite | passed | failed | flaky |
|---|---|---|---|
| 15.5.29 dev server | 133 | 2 | 2 |
| 16.4.6 dev server, fresh data | 132 | 2 | 3 |
| 15.5.29 production image | 131 | 3 | 3 |
| 16.4.6 production image | 134 | 1 | 2 |

- The remaining production failure, `admin.spec.ts:128`, also fails on 15.5.29: its heading selector matches two headings.
- On the 16 dev server `lobby.spec.ts:12` and `public.spec.ts:220` failed in the full run; both passed against the production image, and `public.spec.ts:220` passed alone on the dev server.
- Routing: 173 requests across 12 channel hosts and the apex gave identical status, redirect target, language and security header count on both production images.
- The production container ran with the compose web variables only.
- Existing dev stacks keep old packages in the `node_modules` volume; this workstation's was refreshed with `pnpm install --frozen-lockfile` inside the web container.

## Next action

Commit and push, then run `git pull && ./bin/start.sh --env prd up` on the production host.
