---
pr: 5393
branch: fix/5392-batch-jobs-live-gemini-status
title: "fix(batch-jobs): show live Gemini running status, 24h speaker count, and accurate Stage 5 trigger"
author: jcbowyer
reviewed_at: 2026-12-26
reviewer: github-actions
head_sha: 6bcae921347b355d885eb09400fd665f41c122b0
verdict: approve
---

# PR Review: fix(batch-jobs): show live Gemini running status, 24h speaker count, and accurate Stage 5 trigger

## Summary

Automated review (#648) for PR #5393 on `fix/5392-batch-jobs-live-gemini-status`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/batch_jobs/batch_job_db.py`
- `api/routes/batch_jobs.py`
- `tests/test_batch_job_gemini_live_status_5392.py`
- `web_app/src/components/batch/stageReporting.test.ts`
- `web_app/src/components/batch/stageReporting.ts`
- `web_app/src/pages/BatchJobStatusPage.tsx`
- `web_docs/docs/development/batch-jobs-stage-counts.md`

## CI Status

See the PR checks on `6bcae921347b`.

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
