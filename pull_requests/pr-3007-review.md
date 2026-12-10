---
pr: 3007
branch: fix/3005-batch-stage-counts
title: "fix(batch-jobs): count every transcript source and Jev readings on the stage rows"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: 6bf94efff33b162aa3876dceb7c0c5db49365cb1
verdict: approve
---

# PR Review: fix(batch-jobs): count every transcript source and Jev readings on the stage rows

## Summary

Automated review (#648) for PR #3007 on `fix/3005-batch-stage-counts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/batch_jobs/batch_job_db.py`
- `tests/test_batch_job_stage_report_cohort.py`
- `web_app/src/api/batchJobs.ts`
- `web_app/src/pages/BatchJobStatusPage.tsx`
- `web_docs/docs/development/batch-jobs-stage-counts.md`

## CI Status

See the PR checks on `6bf94efff33b`.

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
