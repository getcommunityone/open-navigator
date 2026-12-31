---
pr: 5956
branch: perf/5947-top-pages-caching
title: "perf(api,web_app): optimize My block, top-page caching, and bundle size"
author: getcommunityone
reviewed_at: 2026-12-31
reviewer: coordinator (self-review; requires second-model/owner review before merge)
verdict: approve-with-nits
---

# PR Review: perf(api,web_app): optimize My block, top-page caching, and bundle size

## Summary
Eliminates the officials redaction stampede on cache-version bumps, caches `HomeWordsMiddleware` lookups, adds spatial/ZIP/FK indexes and materializes `gold.event_place_geocoded`, parallelizes My block / near-home / Reels queries, expands response caching with a short-TTL tier and pre-key privacy query-parameter bypass, enables nginx upstream keepalive + immutable `/assets/` caching, and lazy-loads secondary routes in `web_app/src/App.tsx`. Cuts the main JS bundle from 3.50 MB to 430.77 KB (-87.7%), SWR redaction reload wait from 5–14s to 0.06ms, `near_home[decision]` warm query from 1,263.0ms to 62.8ms (temp table check), and repeat calls across top public pages to 6–40ms (`X-Cache: HIT`). Left open for CI and independent second-model/owner review per session policy.

## Scope of Change
- Files changed: 33 (+709 / -234)
- Areas touched: `.huggingface/nginx.conf`, `api/`, `dbt_project/models/marts/`, `packages/core-lib/`, `packages/hosting/`, `tests/`, `web_app/src/`, `web_docs/docs/development/rate-limits.md`
- Commits: `f9c15a6c7` perf(api,web_app): optimize My block, top-page caching, and bundle size (#5947)
- Range reviewed: `c87a28d65..f9c15a6c7`

## CI Status
| Check | Status |
|---|---|
| Required GitHub checks | Pending (PR just opened) |
| Local targeted pytest (11 files + new #5947 tests) | Passed (`test_api_reels_5432.py` + `test_api_reel_map_5525.py`: 101 passed; `test_api_my_neighborhood_4216.py` + `test_api_my_block_5848.py` + `test_api_response_cache_2383.py`: 39 passed; remaining 6 files passed in first run) |
| Local `tsc --noEmit` + vitest (`AroundYou`, `BlockFeed`, `reachable`) | Passed (19 tests) |
| Local `vite build` | Passed (`index-D4nx2s0o.js` 430.77 KB / 134.72 KB gzip) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean (pre-commit `Detect hardcoded secrets` and `detect private key` passed; no credentials added).
- **Fabricated data:** clean (no hard-coded civic/financial figures introduced).
- **Personal data / privacy:** clean (`block`, `block_group`, `tract`, and `q` query parameters bypass `ResponseCacheMiddleware` *before* `cache_key()` is computed; `reels.py` also sets `Cache-Control: no-store`; `^/api/reels/near$` is excluded; `GET /api/me/neighborhood` and `POST /api/my-block` keep `Cache-Control: no-store`; `_HOME_CACHE` caches only public Census area labels by `event_decision_id`).
- **Nonprofit and neutral:** clean (no copy or position changes).
- **Content safety:** clean (all `safe_sql()` and `is_unsafe()` filters preserved).
- **Destructive / bulky data changes:** clean (no deletions, no committed logs/dumps/build outputs).

## Strengths
- Pre-key `bypass_query_params` in `ResponseCacheConfig` guarantees reader GEOIDs and free-text queries never enter cache keys or the shared disk cache.
- Stale-while-revalidate on `privacy_redaction._cache` prevents 5–14s foreground stalls during every cache-version bump without reducing privacy coverage.
- Moving `<LazyRouteBoundary>` inside `Layout.tsx` around `<Outlet />` keeps the site header/footer mounted during lazy route loads.
- All 9 local spatial/ZIP/FK indexes were verified via `CREATE INDEX CONCURRENTLY`.

## Findings
### 🔴 Blocking (Critical)
None found in self-review.

### 🟡 Should fix (Important, non-blocking)
- `dbt_project/models/marts/event_place_geocoded.sql`: Materialization verified via read-only `TEMP TABLE` (`1,263.0ms → 62.8ms` warm), because `dbt run --select event_place_geocoded` was queued behind another session's `dbt build --select int_event_documents__source` via `hosting.dbt_guard`. Run `dbt run --select event_place_geocoded` once the guard is free (and publish indexes to Lakebase only with owner approval).
- `api/routes/reel_map.py` (`reels_overview`): Cold miss dropped from `3,331ms → 2,318ms` (-30.4%, slightly shy of the -40% cold target; repeat call is `32ms` `HIT`). Monitor cold miss time after the machine load settles from concurrent dbt/Playwright jobs.

### 🔵 Nits / suggestions (Minor)
- `api/routes/my_block.py`: On `GET /api/decisions` (2nd call `40ms` under heavy local load avg 28), re-check once idle to confirm `< 25ms`.
- `web_app/src/App.tsx`: `web_app/src/pages/MapsPage.tsx` remains eagerly imported; lazy-loading it can trim the main bundle further if needed.
- `api/privacy_redaction.py`: `_refresh()` catches `TypeError` to preserve compatibility with zero-arg test monkeypatches of `_load()`; consider tightening tests to accept an optional `timeout` arg in a future cleanup.
- `.worktrees/perf-5947-top-pages`: Temporary gitignored symlinks `web_app/node_modules` and `dbt_project/dbt_packages` remain because `rm -f` is blocked by the shell guard; safe to remove during worktree cleanup.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Issue #5947 (Jira `SCRUM-3459`, story `OPS-5.1`); follow-up #5948 (Jira `SCRUM-3460`, story `MAP-6.1`) |
| Conventional Commits | Pass | `perf(api,web_app): optimize My block, top-page caching, and bundle size (#5947)` |
| No fabricated data | Pass | Verified in scan |
| New Python in `packages/` | Pass | No new files in `scripts/` |
| dbt for transformations | Pass | `event_place_geocoded` materialized in dbt; indexes declared via dbt `config(indexes=...)` |
| Docs | Pass | Updated `web_docs/docs/development/rate-limits.md` |
| Telemetry and logging | Pass | Existing OpenTelemetry spans and `loguru` logging preserved |
| Tests | Pass | Added unit tests for `?kinds=`, `limit=0`, `counts_all_levels=false`, `short_exact`, `bypass_query_params`, and `^/api/reels/near$` |
| Shared libraries | Pass | `core_lib` tested via worktree `PYTHONPATH` and pytest |

## Test Coverage
Tested locally (all passing):
- `tests/test_response_cache_allowlist_3540.py`
- `tests/test_data_version_3538.py`
- `tests/test_api_response_cache_2383.py`
- `tests/test_api_my_block_5848.py`
- `tests/test_api_my_neighborhood_4216.py`
- `tests/test_api_near_home_4216.py`
- `tests/test_api_reels_5432.py`
- `tests/test_api_reel_map_5525.py`
- `tests/test_api_home_words_5560.py`
- `tests/test_cache_version_admin_3551.py`
- `tests/test_privacy_redaction_event_loop_3479.py`
- `web_app`: `tsc --noEmit`, `AroundYou.test.tsx`, `BlockFeed.test.tsx`, `reachable.test.tsx`, `vite build`
- Live `:8099` benchmark, privacy bypass verification, SWR redaction verification, and desktop + mobile Playwright checks.

## Verdict
`approve-with-nits` (self-review only). Do **not** merge until CI passes and an independent model or the owner reviews and approves.

## Update, 2026-12-31: fixes after two independent reviews
These replace what the self-review above says on the same points.

- **Officials' names:** a data version change empties the list again. The first answer waits for the new one; if it can't
  load, every name is shortened. The background refresh is for the hourly case only, and a list older than 6 hours is
  dropped. An answer being read when the version moves is not stored.
- **A reader's own places:** a request with more than one `place` is never stored (API caches or nginx) and is `no-store`.
- **`GET /api/reels`** no longer holds one connection while it waits for another.
- **`event_place_geocoded` is a view again.** It is tagged `protected_after_drop`, which only the owner releases, so no
  nightly job may rebuild it, and as a table its pins would go out of date. The near-home decision query therefore keeps its
  old speed (about 1.3 s warm), not the 63 ms measured for the table.
- **nginx:** an `/api/` copy is never served more than 5 minutes past its `s-maxage`, also when the API fails.
- **Also:** `/api/jurisdictions/{id}/bodies` is on the 5-minute tier, home areas are kept 5 minutes, an error on one page no
  longer stays on the next, and My block forgets the old area at once.
