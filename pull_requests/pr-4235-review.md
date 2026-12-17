---
pr: 4235
branch: fix/4228-find-channels-progress
title: "fix(batch-jobs): show real Discover progress and stop runs started outside the page"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 6871e6f568c78183d53f8e4eb5d8084325c3cbe3
verdict: approve
---

# PR Review: fix(batch-jobs): show real Discover progress and stop runs started outside the page

## Summary

Automated review (#648) for PR #4235 on `fix/4228-find-channels-progress`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/batch_jobs/batch_job_db.py`
- `api/batch_jobs/discover_misses.py`
- `api/batch_jobs/held_places.py`
- `api/routes/batch_jobs.py`
- `tests/db/test_discover_all_gov_types_3072.py`
- `tests/test_batch_job_stop_outside_4228.py`
- `tests/test_discover_misses_1592.py`
- `web_app/src/api/batchJobs.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/discoverSplit.test.ts`
- `web_app/src/lib/discoverSplit.ts`
- `web_app/src/lib/launchVanished.ts`
- `web_app/src/pages/BatchJobStatusPage.tsx`
- `web_docs/docs/development/batch-jobs-stage-counts.md`
- `web_docs/docs/development/batch-load-tab.md`

## CI Status

See the PR checks on `6871e6f568c7`.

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
