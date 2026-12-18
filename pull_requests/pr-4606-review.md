---
pr: 4606
branch: feat/4593-discover-eta
title: "feat(batch-jobs): Discover shows places per day, an honest ETA and a live Last activity (#4593)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: ee1923162fef3f6b1ea617045f117f30f808e70f
verdict: approve
---

# PR Review: feat(batch-jobs): Discover shows places per day, an honest ETA and a live Last activity (#4593)

## Summary

Automated review (#648) for PR #4606 on `feat/4593-discover-eta`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/batch_jobs/batch_job_db.py`
- `api/batch_jobs/discover_eta.py`
- `api/routes/batch_jobs.py`
- `tests/test_discover_eta_4593.py`
- `tests/test_discover_last_activity_770.py`
- `web_app/src/api/batchJobs.ts`
- `web_app/src/components/batch/DiscoverPaceDetails.test.tsx`
- `web_app/src/components/batch/DiscoverPaceDetails.tsx`
- `web_app/src/components/batch/discoverPaceLogic.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/BatchJobStatusPage.tsx`
- `web_docs/docs/development/batch-jobs-stage-counts.md`

## CI Status

See the PR checks on `ee1923162fef`.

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
