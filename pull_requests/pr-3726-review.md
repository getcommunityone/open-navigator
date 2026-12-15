---
pr: 3726
branch: feat/646-search-places-handoff
title: "feat(web): link unified search to the Places browser (banner + empty CTA)"
author: cloud worker 6 (Claude Code)
reviewed_at: 2026-12-15
reviewer: coordinator (cloud worker 6), against .claude/review-rubric.md
verdict: approve-with-nits
---
# PR Review: feat(web): link unified search to the Places browser (banner + empty CTA)

## Summary
Adds a link the person chooses from unified search into the Places browser: a "Browse all places →" banner, plus an
empty-state link that names the query. It also fixes jurisdiction hits, which linked to a URL with no route. The
logic sits in a pure, tested function (`placesHandoffMode`), and the component only renders it. There is no redirect,
and Places is not added to the type filter. The full vitest suite and tsc pass. Approve with nits.

## Scope of Change
- Files changed: 8 (web_app helper + component + 2 tests, UnifiedSearch wiring, API URL + test, design doc)
- Areas touched: web_app / api / web_docs
- Commits: feat(web): link unified search to the Places browser (banner + empty CTA)
- Range reviewed: `origin/main..feat/646-search-places-handoff`

## CI Status
| Check | Status |
|---|---|
| Frontend Build / Documentation Build / Backend Tests / API Types | see PR checks on the head commit |

## Scans (secrets, fabricated data, personal data, destructive data changes)
All clean. No figures are shown; the query string goes into a link only.

## Strengths
- Scope-label rule: the carried `q`/`state` become the Places page's own URL filters, so its scope UI shows them.
- `levels` is emitted under the name Places reads, which avoids the silent filter loss the design page warns about.
- The empty state renders outside the `searchResults &&` block, so it still shows when the whole search returned nothing.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `UnifiedSearch.tsx`: "Advanced → Jurisdictions checked" is read as "types narrowed and Places kept", because every type is on by default. The design page now records this. If the owner wants the banner on every search, that's a one-line change in `placesHandoffMode`.
- The URL fix for hits was listed in the design page as a separate bug (#647, closed without the change). The issue's Done when includes it, so it ships here.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/646-...`, `Closes #646` |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| Scope label matches filter | ✅ | params carried into Places' own filters |
| Match evidence | n/a | |
| Docs | ✅ | search-places-handoff.md |
| Telemetry | n/a | no new route |
| Tests | ✅ | helper, component and API URL tests |

## Test Coverage
`npx vitest run` (2,853 tests passed), `npx tsc --noEmit`, `pytest tests/test_api_jurisdiction_hit_url_646.py
tests/test_api_special_district_search_2873.py` (8 passed). No browser run against a live API.

## Verdict
approve-with-nits: merge when the required checks are green.
