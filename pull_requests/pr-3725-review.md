---
pr: 3725
branch: chore/2413-markercluster-guard-zoom
title: "chore(map): pin the markercluster internals the guard uses and serve the camera street-level zoom"
author: claude (cloud worker 3)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: chore(map): pin the markercluster internals the guard uses and serve the camera street-level zoom

## Summary
Meets both Done-when checks of #2413: a unit test fails if the leaflet.markercluster internals `guardWhileOffMap`
relies on disappear, and `GET /api/alpr-cameras/clusters` returns `individual_zoom`, which the camera map now reads
instead of its own constant. `api.types.ts` is regenerated. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 9 (most of the line count is the regenerated `api.types.ts`)
- Areas touched: api, web_app, web_docs, tests
- Commits: chore(map): pin the markercluster internals the guard uses and serve the camera street-level zoom
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Backend Tests, Frontend Build, Documentation Build, API Types | see the PR's checks on the head commit |

## Scans (secrets, fabricated data, personal data, destructive data changes)
Clean on all four. `individual_zoom` is a map setting, not data shown as a figure.

## Strengths
- The pin reads the installed library's source, so it checks the version `npm ci` actually installs.
- `fitOf` and `isStreetLevel` stay pure and are unit-tested.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The pin matches source text (argument names included), so a cosmetic rewrite in a markercluster release fails it too.
  That's the intended direction (check the guard on any upgrade).
- Before the first clusters answer, a county click fits at most to the map's `maxZoom` (18) rather than 17.
- The regenerated `api.types.ts` also carries routes already on `main` that the committed file lacked.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `chore/2413-...`, `Closes #2413` |
| Conventional Commits | Yes | |
| No fabricated data | Yes | |
| Docs | Yes | `deflock-alpr-cameras.md` |
| Tests | Yes | API field, guard pin, street-level helper |
| Telemetry and logging | n/a | no new route |

## Test Coverage
`tests/test_api_alpr_camera_points.py` 11 passed (Python 3.11 venv from `requirements.txt`); vitest 9 passed on the two
touched test files; `npx tsc --noEmit` clean.

## Verdict
approve-with-nits.
