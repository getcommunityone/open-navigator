---
pr: 3836
branch: feat/2297-conversion-events-endpoint
title: "feat(api): identity-free POST /api/conversion-events"
author: claude (cloud worker 4, round 3)
reviewed_at: 2026-12-15
reviewer: claude (api-specialist read-only pass, findings verified against the code)
verdict: approve
---

# PR Review: feat(api): identity-free POST /api/conversion-events

## Summary

Refs #2297, step 3 of `meeting-actions-and-conversions.md`. It adds `POST /api/conversion-events`, which appends one
identity-free row per meeting action step to `bronze.bronze_conversion_event`. It also adds the route's rate limit,
tests and the docs note. It changes no dbt model, seed or served column. It isn't an owner-only merge: no paid compute,
nothing published outside the repo, no deletion and no rule change. The table is new and append-only.

## Scans

- **Secrets:** none.
- **Fabricated data:** none. The route only stores what a client sends and serves no figures.
- **Personal data:** none stored.
  - The body is a closed list (`extra="forbid"`), and tests send 15 identity keys and get 422 with nothing stored.
  - No header, IP, user agent or cookie reaches the row (tested).
  - `received_at` is truncated to the hour.
  - The primary key is a random uuid, so ids don't order events.
  - The warning log names only the exception class.
- **Destructive changes:** none. `CREATE TABLE IF NOT EXISTS` only.

## Findings

The read-only pass found three should-fix items. All are fixed in this PR and covered by tests:

1. `get_db_pool()` could raise `OSError`/`PostgresError` outside the handled block, which gave a 500. Opening the pool
   now sits inside the same handling and answers 503 (`test_pool_that_cannot_connect_answers_503`).
2. `CREATE TABLE IF NOT EXISTS` ran on every event, which took a lock each time and risked a create race. It now runs
   once per process, and a lost race (`UniqueViolationError`) counts as ready (`test_table_is_created_once_per_process`).
3. The slug checks were loose. `jurisdiction_id` must now end in `_<GEOID digits>`, `topic_slug` is capped at 60, and
   the checks use `fullmatch`, so a trailing newline is refused (tested). They remain shape checks, not lookups. The
   docs say so, and step 6 counts only values that join to a real topic and place.

### 🔴 Blocking
None.

### 🟡 Should fix
None remaining.

## Nits
- `step` is a `str` checked by the model validator, so OpenAPI doesn't list the allowed steps. The design page lists
  them.
- The table isn't yet a declared dbt source. Step 6 (`conversion_event_daily`) declares it when it reads it.

## Checks
- `pytest tests/test_api_conversion_events.py`: 36 passed. Every `tests/` file that imports `api.main` or the rate
  limiter: 150 passed (Python 3.11, `requirements.txt`).
- Ruff is clean on the new files.
- Not run: the insert against a live Postgres. The SQL is plain, but the route still needs `gen_random_uuid()`
  (Postgres 13+) and DDL rights on `bronze` for the API role. Without them the route answers 503 and logs it.
