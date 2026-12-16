---
pr: 3802
branch: fix/3695-batch-launch-status-slow
title: "fix(batch-jobs): keep Run buttons when the launch status call is slow"
author: claude (cloud worker 5)
reviewed_at: 2026-12-15
reviewer: api-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: fix(batch-jobs): keep Run buttons when the launch status call is slow

## Summary
`GET /api/batch-jobs/launch` used to run the dashboard totals query on every 4-second poll. On a loaded machine that took 3 to 30 s, so polls piled up and the page's 10 s timeout hid every Run and Stop button without a word. Overlapping polls now share one short-lived (15 s) computation. With no live launch, a poll answers from the last totals (up to 5 min old) and refreshes them in the background. Stop clears the cache. A failed query, or a refresh that started before Stop, is never cached. The page now says "Checking…" or "Couldn't check… Try again" instead of going blank. The response shape is unchanged. Approve with nits.

## Scope of Change
- Files changed: 7 (+370 / -4)
- Areas touched: api, web_app, web_docs, tests (root `conftest.py`)
- Commits:
  - 6ac33c9 fix(batch-jobs): keep Run buttons when the launch status call is slow
  - d162b3e fix(batch-jobs): never cache a failed totals query or a pre-Stop refresh
- Range reviewed: `a40d677..d162b3e`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at time of writing (local `tsc --noEmit` clean) |
| Documentation Build | pending |
| Backend Tests | pending (local run green, see below) |
| API Types | pending (no route or model change) |

The merge waits for all four required checks to go green.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. The page shows status text only, and the cache holds real query results. A failed query is never kept.
- Personal data: clean.
- Destructive data changes: clean. Nothing in data/cache is touched.

## Strengths
- Single-flight is done right:
  - the task is held in a module global;
  - `asyncio.shield` means a cancelled request can't cancel the shared refresh;
  - the loop-identity check keeps `asyncio.run`-per-test safe;
  - every cache access is on the event loop.
- The first call after the API starts still waits, so `busy` is never guessed.
- The POST launch guard still reads launch pids and doesn't use the cached `running` count, so stale totals can't start a conflicting launch.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None. Three minor points from the subagent were fixed in d162b3e, each with a test:
- a failed query was cached;
- a refresh in flight when Stop was pressed could land after it;
- a stale value had no maximum age.
### 🔵 Nits / suggestions (Minor)
- `api/routes/batch_jobs.py` `launch_status`: `live` is read and then `wait=live` is decided. A launch started between the two is served the last totals once. Its step still shows through `running_steps` from launch.json, and the next poll corrects it.
- `launch_pipeline` uses a `freshest` value up to 15 s old for `_launch_stalled`. The stall window is 3600 s by default, so this is negligible.
- No OpenTelemetry span is added around the shared refresh. The route is already instrumented by `FastAPIInstrumentor`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `fix/3695-…`, `Closes #3695`; the issue has all four parts |
| Conventional Commits | ✅ | Both commits, with the co-author trailer |
| No fabricated data | ✅ | |
| New Python in `packages/` | ✅ | Nothing in `scripts/` |
| dbt for transformations | n/a | |
| Naming / Keys / Calendar years | n/a | |
| Scope label matches filter | n/a | |
| Docs | ✅ | `web_docs/docs/development/batch-load-tab.md`, new #3695 section |
| Telemetry and logging | ✅ | Existing instrumentation; see nit |
| Tests | ✅ | 7 new backend tests and 3 vitest cases. The backend tests fail on main: they need the new helpers, and a 2 s poll stands in for the old behaviour |
| Shared libraries | n/a | No `packages/` change |

## Test Coverage
- `tests/test_batch_job_launch_status_slow_3695.py` covers:
  - overlapping polls share one query;
  - no live launch means no wait, and the later refresh lands;
  - a live launch waits for fresh totals;
  - the 15 s TTL is reused;
  - a failed query is not cached;
  - a refresh from before Stop is dropped;
  - very stale totals are refreshed.
- `web_app/src/lib/launchStatusGate.test.ts` covers checking, failed, and keeping the buttons after a good poll.
- Run locally:
  - `pytest tests/test_batch_job_*.py tests/test_api_batch_jobs.py`: 156 passed, 2 skipped.
  - `vitest` gate test: 3 passed.
  - `tsc --noEmit`: clean.
  - `ruff`: no new findings.
- Not run here: timing against the real warehouse on the owner's machine.

## Verdict
approve-with-nits. Merge once the four required checks are green.
