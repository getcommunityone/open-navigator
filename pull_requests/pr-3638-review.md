---
pr: 3638
branch: fix/3414-dead-launch
title: "fix(batch-jobs): a launch that dies without an exit status shows as stopped"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: b2ee8d5d347035ad1d18fa3c5baf20bacead2b0c
verdict: approve
---

# PR Review: fix(batch-jobs): a launch that dies without an exit status shows as stopped

## Summary

Automated review (#648) for PR #3638 on `fix/3414-dead-launch`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/batch_jobs.py`
- `tests/test_batch_job_launch_vanished_3414.py`
- `web_app/src/api/batchJobs.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/launchVanished.test.ts`
- `web_app/src/lib/launchVanished.ts`
- `web_app/src/pages/BatchJobStatusPage.tsx`
- `web_docs/docs/development/batch-load-tab.md`

## CI Status

See the PR checks on `b2ee8d5d3470`.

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
