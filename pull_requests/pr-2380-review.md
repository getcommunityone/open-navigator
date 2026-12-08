---
pr: 2380
issue: 2378
branch: feat/2378-api-ready-route
title: "feat(api): /api/ready fails when the serving database can't answer"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: claude-code (/pr-review)
verdict: approve
---

# PR Review: feat(api): /api/ready fails when the serving database can't answer

## Summary

Adds `GET /api/ready` to `api/main.py` (the app the live site serves; its health payload carries `"version":"1.0.0"`). It
runs `SELECT 1` on the serving asyncpg pool under `asyncio.wait_for` and returns 503 with no error detail when the database
can't answer. `/api/health` stays a liveness check. Split from the outage issue #2371, which stays open.

## Scope of Change

- `api/main.py`: the new route, plus `/api/ready` in the rate limiter's `exempt` list.
- `tests/test_api_ready_2378.py`: 6 tests, no database.
- Docs: `deployment/neon-deployment.md` (Monitoring), `development/rate-limits.md`.

## Rubric

- **Issue first / branch / PR body:** #2378 has all four parts; the branch and `Closes #2378` match.
- **Docs with the change:** the governed monitoring page and the rate-limit page are updated.
- **No leaks:** the 503 body is fixed text. A test checks that a host name in the error never reaches the response. The
  log line carries the exception's type and message: asyncpg messages name the user and host, never the password.
- **Behaviour:** `wait_for` cancels a hung pool creation or query. `get_db_pool` sets its global only after
  `create_pool` returns, so a cancelled first call leaves nothing half-made. `async with pool.acquire()` releases the
  connection on cancel. `/api/health` is unchanged, so restart probes don't change.
- **API Types CI** regenerates its types from `api.app:app`, which this PR doesn't touch.
- **No fabricated data / privacy / secrets:** none added.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- `api/app.py` (the Databricks/Docker app in `Dockerfile.app`) has its own `/api/health` and no readiness route. If that
  deployment serves traffic anywhere, it needs the same route. It isn't the app behind www.communityone.com today.

## Verdict

**approve**
