---
pr: 3831
branch: perf/3408-site-points-state-filter
title: "perf(home): drilled state loads its own sites and skips national quote payloads"
author: claude (cloud worker 6)
reviewed_at: 2026-12-15
reviewer: frontend-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: perf(home): drilled state loads its own sites and skips national quote payloads

## Summary
This is the second slice of #3408 (Refs, not Closes). On a drilled state, the shape map now loads only that state's data center sites (`site-points?state=XX`). When the national entry is already cached, the state's sites are cut from it and nothing is fetched. The data center story card no longer loads the national `meeting-mentions` quotes or the per-state speaker quotes while the map is drilled, and its `topics/{id}/states` read asks for no passages. The reviewer found one real low-severity issue: a stale national-quotes error could hide a drilled map. Commit f0b1772 fixed it. One cosmetic nit remains. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 5, plus this review file
- Areas touched: web_app, web_docs, tests
- Commits:
  - cf6b5e2 perf(home): drilled state loads its own sites and skips national quote payloads
  - f0b1772 fix(home): a stale national quotes error no longer hides a drilled map

## CI Status
| Check | Status |
|---|---|
| Frontend Build | see PR checks |
| Documentation Build | see PR checks |
| Backend Tests | see PR checks (no Python changed) |
| API Types | see PR checks (no response model changed) |
| PR conventions | see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. The only new numbers are test rows in `sitePointsQuery.test.ts`.
- Personal data / privacy: clean. No new fields are served.
- Destructive or bulky data changes: none.

## Strengths
- Reuses the existing `?state=` filter on the route, so the API contract is unchanged.
- #2784 still holds: a drill from the squares map reuses the national cache, and a state entry never fills the national key. Tests cover both.
- The `quotes_per_state=0` key is the same entry the hero prefetch already warms.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
- Fixed in f0b1772. `HomeDataStories.tsx:385` checked `national.isError` on a drilled map. A disabled query keeps its last error, so a failed national load followed by a drill showed "The map could not be loaded". The check is now `!mapState && national.isError`.
### 🔵 Nits / suggestions (Minor)
- During the squares-to-shape fly-in, the state hover quotes can drop a frame early, because `quotes` empties as soon as `mapState` is set. This is cosmetic.
- The state site entry is refreshed from the national entry, if one exists, after 30 minutes, so it can be as old as the national data. That is acceptable.

## Repo-Rule Compliance
| Rule | Status |
|---|---|
| Issue first, branch names issue | ✅ `perf/3408-…`, Refs #3408 |
| Conventional Commits | ✅ |
| No fabricated data | ✅ empty quotes show no card |
| Scope label matches filter | ✅ the sites drawn are the drilled state's |
| Docs with the change | ✅ `site-look-and-navigation.md` |

## Test Coverage
- New: three tests in `sitePointsQuery.test.ts` (direct drill fetches the state only; a drill from the national cache does not fetch; a state entry never fills the national entry).
- Full vitest run: 359 files and 2951 tests pass. `tsc --noEmit` is clean.

## Verdict
approve-with-nits. Merge once the required checks are green.
