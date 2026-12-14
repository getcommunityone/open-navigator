---
pr: 3544
branch: perf/3539-no-db-wakeups
title: "perf(api): no database wake-ups at startup, on readiness polls or on every signed-in request"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: github-actions
head_sha: 3c4e0f4d01d6a06038ed31f2e67ef4aee460aadc
verdict: approve
---

# PR Review: perf(api): no database wake-ups at startup, on readiness polls or on every signed-in request

## Summary

Automated review (#648) for PR #3544 on `perf/3539-no-db-wakeups`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.huggingface/start.sh`
- `api/auth.py`
- `api/db_activity.py`
- `api/main.py`
- `api/routes/batch_jobs.py`
- `api/routes/search_postgres.py`
- `tests/test_api_ready_2378.py`
- `tests/test_last_login_throttle_3539.py`
- `tests/test_route_gating.py`
- `web_app/src/api/batchJobs.ts`
- `web_app/src/api/batchJobsStream.test.ts`
- `web_app/src/pages/BatchJobStatusPage.tsx`
- `web_docs/docs/deployment/authentication-setup.md`
- `web_docs/docs/deployment/neon-deployment.md`

## CI Status

See the PR checks on `3c4e0f4d01d6`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**
