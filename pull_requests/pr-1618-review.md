---
pr: 1618
branch: fix/1617-stats-route-hardening
title: "fix(api): offload blocking DB queries, fix connection leaks, and bound cache in stats route"
author: BlueHopper6
reviewed_at: 2026-12-02
reviewer: claude (agent /pr-review, supersedes the automated #648 pass)
head_sha: 33c49aa4
verdict: approve-with-nits
---

# PR Review: fix(api): offload blocking DB queries, fix connection leaks, and bound cache in stats route

## Summary

Closes #1617. Hardens `api/routes/stats.py`:
- DB URL resolution across `OPEN_NAVIGATOR_DATABASE_URL`, `NEON_DATABASE_URL_DEV`, `NEON_DATABASE_URL` and `DATABASE_URL`, with `postgres://` normalization.
- A `_db_connection()` context manager that rolls back on error and always closes.
- `asyncio.to_thread()` around the blocking psycopg2 work in the async handlers.
- A lock-guarded, bounded (256), monotonic-TTL `OrderedDict` cache, and an exact-key / `county:{state}:` / `city:{state}:` prefix eviction on refresh. This fixes the old `startswith('state:MA')` collision.
- 500 responses no longer echo internal exception text.
- New offline tests in `tests/test_stats_route.py`. Response shapes are unchanged.

## Scope of Change

- `api/routes/stats.py`
- `tests/test_stats_route.py`

## CI Status

All required checks green on `753a16ce` (Backend Tests, Frontend Build, Documentation Build, API Types).

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** the automated pass matched `postgresql://postgres:<pw>@localhost:5433/open_navigator`. It is the local dev default, and it was **already on main** in this file and about 10 others: the PR renames `LOCAL_DB_URL`'s default to `_DEFAULT_LOCAL_DB_URL`. It is not introduced here, so it is not blocking. Repo-wide removal is tracked in #1625. The test file uses dummy `u:p@db.example` DSNs.
- **Fabricated data:** see 🟡 below (pre-existing, not introduced).
- **Personal data / destructive changes:** none. The route is read-only SELECTs.

## Strengths

- Fixes real connection leaks; `calculate_stats()` now reuses one connection instead of three.
- Removes event-loop blocking in three async handlers.
- The cache is bounded, thread-safe and uses monotonic time; eviction no longer clobbers other states.
- Internal errors are redacted from HTTP responses.

## Findings

### 🔴 Blocking (Critical)

None. The automated finding was the pre-existing local default DSN (tracked in #1625).

### 🟡 Should fix (Important)

- **Fabricated fallback numbers (pre-existing):** `get_cached_stats` still returns hard-coded counts on any DB error (`'nonprofits_display': '43,726'`, `'jurisdictions_display': '925'`, ...). This violates CLAUDE.md "No Fabricated Data". It was already on main and this PR does not change it, so it is tracked separately in #1626 rather than blocking here.

### 🔵 Nit (Minor)

- `_resolve_db_url()` now falls through to `NEON_DATABASE_URL` (prod) when the local and dev vars are unset. That is acceptable for this read-only route, but it differs from the other routes. Worth aligning with `api/database.py` resolution in #1625.
- `LOCAL_DB_URL` is still computed at import time but `_db_connection()` re-resolves on each call. The module constant is now unused by the code path; consider removing it.

## Verdict

**approve-with-nits**
