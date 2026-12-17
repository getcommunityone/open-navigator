---
pr: 4158
branch: perf/4139-search-query-budget
title: "perf(search): count-only tab counts, a four-type preview and a bounded search cache"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 1) with an api-specialist read-only reviewer
verdict: approve-with-nits
---

# PR Review: perf(search): count-only tab counts, a four-type preview and a bounded search cache

## Summary
Cuts the queries one search sends (#4139): the tab-counts call sends `counts_only=true` with a small fallback call
for the types that can't be counted that way, the typing preview asks for 4 types instead of 9, and `GET /api/search`
answers are kept in a bounded in-process cache keyed on the normalized parameters and the served data version,
cleared on publish. The reviewer found three real defects in the first commit; all three are fixed in the second
commit with tests. Verdict: approve-with-nits.

## Scope of Change
- Files: `api/search_cache.py` (new), `api/routes/search.py` (decorator + degraded marking), `api/routes/cache_admin.py`,
  `conftest.py`, `tests/test_api_search_cache_4139.py`, `web_app/src/lib/searchTabCounts.ts` (+ test),
  `web_app/src/pages/UnifiedSearch.tsx`, `web_docs/docs/development/search-cache-and-query-budget.md`, `api-warm-up.md`
- Areas touched: api, web_app, web_docs, tests

## CI Status
| Check | Status |
|---|---|
| Backend Tests | pending at review time; `pytest tests` passed locally on the first commit (3603 passed, 93 skipped); the cache tests pass on the fix commit (45 passed with the cache-admin tests) |
| Frontend Build, Documentation Build, API Types | pending at review time; `tsc --noEmit` clean, vitest passing |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. Totals come only from the API; a type neither call can total stays out of
  `type_totals` (no tab), never a made-up zero. Cached answers are the database's own answers.
- Personal data: clean. `/api/search` takes no session, cookie or user; the wrapper refuses a route that takes a
  `Request`, a `Depends()` or a user parameter, so no reader-specific answer is shared.
- Destructive data changes: none.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking) — all fixed in this PR
- `api/search_cache.py` `current_data_version`: called `mw.current_version()`, but it is a property, so the call
  raised, was swallowed, and the key never held the version. **Fixed** (property read) with a test that uses the real
  `ResponseCacheMiddleware`.
- `web_app/src/lib/searchTabCounts.ts`: with only the Legislation tab selected, `types` became empty and the API would
  count every type. **Fixed**: no call, empty totals; test added.
- `api/search_cache.py`: the per-key lock was not removed when the route raised (a 400 or a cancel), so unique failing
  requests grew the lock map. **Fixed** with `finally`; test added.
### 🔵 Nits / suggestions (Minor)
- A hit returns `filters.types` in the first caller's order (cosmetic).
- With jurisdictions selected (no count query), the fallback `limit=1` call runs on every tab-count refresh; still
  about 2 queries instead of about 15 row searches.
- Aliases (`contacts` vs `leaders`) get separate cache entries; less sharing, never a wrong answer.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `perf/4139-...`, `Refs #4139` (the Lakebase before/after timings remain) |
| Conventional Commits | Pass | co-author trailer present |
| No fabricated data | Pass | counts stay real; partial answers never kept |
| Match evidence on results | Pass | snippets unchanged; a hit returns the same rows |
| Docs with the change | Pass | `search-cache-and-query-budget.md` |
| Tests | Pass | 12 API tests, 6 frontend tests |
| No `scripts/` additions | Pass | |
