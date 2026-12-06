---
pr: 2154
branch: feat/1295-census-map-drill-url
title: "feat(explorer): carry census map drill state in the URL"
author: claude (agent session)
reviewed_at: 2026-12-06
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(explorer): carry census map drill state in the URL

## Summary
The census drill-down map now reads `?state=`, `?county=` and `?level=` on load and mirrors its drill state back to the URL, so a reload or shared link restores the same view and scope label. Parsing is a pure, tested helper that drops invalid or inconsistent values instead of guessing. The page change is small: state is seeded from the helper and an effect writes it back with `replace`. Checks pass. One nit on Back behaviour.

## Scope of Change
- Files changed: 3 (+123 / -16)
- Areas touched: web_app
- Commits: 1d7d37e feat(explorer): carry census map drill state in the URL (#1295)
- Range reviewed: `61324da..1d7d37e`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean (FIPS/USPS code table moved, not new data).
- Personal data / privacy: clean. The address-pin "local" view writes nothing about the address or location to the URL; only state/county already chosen.
- Destructive or bulky data changes: clean.

## Strengths
- Validation is strict and explained: the county must belong to the state, and a level needs its anchor.
- Other query params are preserved, and the effect skips no-op writes (`next.toString() === prev.toString()`), so there's no render loop.
- Moving the FIPS tables out of the page shrinks a very large component.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `web_app/src/pages/CensusDrilldownMapPage.tsx` (URL mirror effect): `replace: true` means Back leaves the page instead of stepping up a drill level. The issue's Done when asks only for reload, so this meets it; whether drill steps should push history is a separate UX call.
- `initialDrill` is computed once (`useMemo(..., [])`), so editing the URL in place (same route, no remount) won't re-drill. That's acceptable for deep links, which mount fresh.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/1295-…`, `Closes #1295` |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Yes | |
| New Python in `packages/` | n/a | |
| dbt for transformations | n/a | |
| Naming | Yes | URL uses 2-letter state code, geoid |
| Keys | n/a | |
| Calendar years | n/a | |
| Scope label matches filter | Yes | Label derives from the same state the URL seeds |
| Match evidence on filtered tiles | n/a | |
| Docs | n/a | The issue names no docs page; no contract or operator change |
| Telemetry and logging | n/a | |
| Tests | Yes | 7 unit cases on parse/apply |
| Shared libraries | n/a | |

## Test Coverage
- `tsc --noEmit` clean; full `vitest run` 1703 passed; `npm run build` OK.
- The page itself wasn't exercised in a browser (no map data in the session).

## Verdict
approve-with-nits. Merge once the required CI is green.
