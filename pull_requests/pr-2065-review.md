---
pr: 2065
branch: chore/1942-retire-census-map-legacy
title: "chore(web): retire legacy /data-explorer/map-legacy routes and CensusMapPage"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: research subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: chore(web): retire legacy /data-explorer/map-legacy routes and CensusMapPage

## Summary
PR #2065 closes #1942 by deleting the retired 4,144-line `web_app/src/pages/CensusMapPage.tsx` rollback page, removing its import and three legacy route definitions from `web_app/src/App.tsx`, and replacing them with a wildcard `<Route path="map-legacy/*" element={<MapLegacyAliasRedirect />} />` backed by `resolveMapLegacyRedirect` in `web_app/src/utils/dataExplorerPaths.ts`. Legacy `us`, `state`, `place`, and bare `/data-explorer/map-legacy` bookmarks redirect cleanly to canonical `/data-explorer/map/*` routes (collapsing `state` and `place` directly to `/data-explorer/map/us/:vintage/:metric` in one hop while preserving query strings), and a stale `CensusMapPage.tsx` comment in `CensusDrilldownMapPage.tsx` is updated. All four mandatory scans are clean, no dangling imports or runtime references to `CensusMapPage` or `map-legacy` remain, and `tsc --noEmit`, `eslint`, and `vitest` pass locally. All three minor nits from review were addressed (case-insensitive matching + trailing-slash normalization + tests on branch, and follow-up issue #2066 filed for newly unreferenced helpers). Verdict: **approve-with-nits**.

## Scope of Change
- Files changed: 5 (+62 / -4,152, excluding `pull_requests/pr-2065-review.md`)
- Areas touched: web_app
- Commits:
  - `ef2113be` chore(web): retire legacy /data-explorer/map-legacy routes and CensusMapPage
  - `d8a87956` docs(pr-2065): auto-write rubric review [skip review]
  - follow-up commit addressing minor nits and updating this review
- Range reviewed: `origin/main..HEAD` (excluding `pull_requests/pr-2065-review.md`)

## CI Status
| Check | Status |
|---|---|
| CI - Build & Test / Frontend Build (TypeScript + Vite) | pass on `ef2113be` (re-verify on final head) |
| CI - Build & Test / Documentation Build (Docusaurus) | pass on `ef2113be` (re-verify on final head) |
| CI - Build & Test / Detect Docker-relevant changes | pass on `ef2113be` (re-verify on final head) |
| CI - Build & Test / Backend Tests (Python) | re-verify on final head |
| CI - Build & Test / API Types (OpenAPI -> TypeScript) | re-verify on final head |
| PR conventions / PR conventions (linked issue) | pass on `ef2113be` (re-verify on final head) |
| PR conventions / Write pull_requests/pr-N-review.md | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. No API keys, credentials, tokens, `.env` entries, or cookies in the diff.
- **Fabricated data in a served path:** clean. No hard-coded or placeholder statistics added to `web_app/src/` outside tests; `dataExplorerPaths.test.ts` uses sample route segments only.
- **Personal data / Privacy and data ethics (`AGENTS.md`, #1080):** clean. Pure client-side route redirection and dead-page removal; no user data stored, logged, or collected.
- **Destructive or bulky data changes:** clean. No `data/cache/` deletions, no warehouse changes outside dbt, and no bulky artifacts committed (net -4,090 lines).

## Strengths
- Cleanly eliminates 4,144 lines of duplicated legacy map code (`CensusMapPage.tsx`) so fixes cannot land only on the retired page again (#1184).
- Extracts redirect logic into a pure, testable helper `resolveMapLegacyRedirect(pathname, search)` in `web_app/src/utils/dataExplorerPaths.ts` instead of inlining regex logic in `App.tsx`.
- Collapses legacy `state` and `place` drilldown URLs directly to `/data-explorer/map/us/:vintage/:metric` in a single `<Navigate ... replace />` hop rather than double-redirecting through `LegacyStatePlaceRedirect`, while preserving query strings.
- Verified with the installed `react-router-dom` (`^7.18.7`) `matchRoutes` that `<Route path="map-legacy/*" />` under `<Route path="data-explorer" />` matches bare `/data-explorer/map-legacy`, `/data-explorer/map-legacy/`, and all `/us/...`, `/state/...`, `/place/...` subpaths without matching unrelated prefixes like `/data-explorer/map-legacy-other`.
- Repo-wide case-insensitive `git grep -in "map-legacy\|censusmappage"` confirms zero dangling imports or live code/doc references remain.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
1. **Fixed on branch:** `web_app/src/utils/dataExplorerPaths.ts:54,59` — added `/i` flag to both regexes and stripped trailing slashes on `rest` (`rest.replace(/\/+$/, '')`) to match React Router's case-insensitive matching and keep canonical paths slash-free.
2. **Tracked as follow-up issue #2066:** newly unreferenced helpers left behind after deleting `CensusMapPage.tsx` (`CensusRaceBarChart.tsx`, `censusMapNarrative.ts`, `GiniIncomeInequalityLetterLegend`, `censusMapPathPrefix`).
3. **Fixed on branch:** `web_app/src/utils/dataExplorerPaths.test.ts` — added trailing-slash and mixed-case test cases for `us` and `state` legacy routes.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `chore/1942-retire-census-map-legacy`, PR body says `Closes #1942`; issue #1942 includes Problem, Done when, Contract, and Read first |
| Conventional Commits | Yes | `ef2113be` uses `chore(web): retire legacy /data-explorer/map-legacy routes and CensusMapPage` with `Co-authored-by` trailer |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | n/a | Frontend-only change |
| dbt for transformations | n/a | No dbt or SQL changes |
| Naming | n/a | No data model or API contract changes |
| Keys | n/a | No dbt models touched |
| Calendar years | n/a | Unchanged |
| Scope label matches filter | Yes | Redirects preserve query parameters (`search`) across legacy-to-canonical navigation |
| Match evidence on filtered tiles | n/a | No search tiles or highlight snippets touched |
| Docs | Yes | Verified `web_docs/` has no references to `CensusMapPage` or `/data-explorer/map-legacy` |
| Telemetry and logging | Yes | Existing `RouteChangeTracer` in `App.tsx` automatically records the redirected pathname without query string |
| Tests | Yes | New unit tests in `web_app/src/utils/dataExplorerPaths.test.ts` cover all redirected route shapes, trailing slashes, mixed case, and query-string preservation |
| Shared libraries | n/a | `packages/` untouched |

## Test Coverage
- `cd web_app && ./node_modules/.bin/vitest run src/utils/dataExplorerPaths.test.ts` -> **pass**
- `cd web_app && ./node_modules/.bin/eslint src/App.tsx src/utils/dataExplorerPaths.ts src/utils/dataExplorerPaths.test.ts --max-warnings 0` -> **pass** (0 errors, 0 warnings)
- `cd web_app && ./node_modules/.bin/tsc --noEmit` -> **pass**
- `cd web_app && npm run build` -> **pass**

## Verdict
**approve-with-nits.** No blocking or should-fix issues found; nits addressed on branch and follow-up tracked in #2066. Ready to squash-merge once all required CI checks are green on the final head commit.
