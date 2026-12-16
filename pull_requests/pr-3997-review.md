---
pr: 3997
branch: perf/2539-places-prewarm
title: "perf(api): warm the topic places cache after a restart"
author: claude (cloud worker 4, round 5)
reviewed_at: 2026-12-16
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: perf(api): warm the topic places cache after a restart

## Summary
Adds a background warm-up that calls the `/places` route for every state and side once the API is up, so the first reader after a restart is served from the cache #3279 added. It is off unless `TOPIC_PLACES_PREWARM` names topic ids (#3539: a boot must not wake the database), runs two reads at a time, skips a failing state, and never blocks or fails startup. No response change. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 4 (api, tests, web_docs)
- Commit: perf(api): warm the topic places cache after a restart

## CI Status
| Check | Status |
|---|---|
| Frontend Build | see the PR checks |
| Documentation Build | see the PR checks |
| Backend Tests | see the PR checks |
| API Types | see the PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: none; the warm-up stores only the route's own real answers (the route caches only `available` answers).
- Personal data: none.
- Destructive data changes: none.

## Strengths
- Reusing the route itself means the warm cache is exactly what a reader would get.
- Off by default and bounded concurrency, so no surprise warehouse load.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- The warm-up runs once per boot; after the 15-minute TTL the cache goes cold again. A periodic refresh could follow if the live p95 needs it.
- The state list is hard-coded (50 + DC) rather than read from a shared constant.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch name | Yes | #2539 |
| Conventional Commits | Yes | |
| OpenTelemetry | Yes | the route's own span covers each warm call |
| Loguru | Yes | |
| No fabricated data | Yes | |
| Docs with the change | Yes | `topic-map-public-comment.md` |

## Test Coverage
- `tests/test_topic_places_prewarm_2539.py`: 10 pass; with the places and cache-admin tests 34 passed, 2 skipped (Python 3.11). Live p95 not measured (owner-gated deploy).

## Verdict
approve-with-nits. Merge once the required checks are green.
