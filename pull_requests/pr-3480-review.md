---
pr: 3480
branch: fix/3475-videos-row-by-platform
title: "fix(batch-jobs): the Videos row counts every video we hold, by platform (#3475)"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: github-actions
head_sha: 135f9d4cf30f66d6cfc461b5822784d23e5123f0
verdict: approve
---

# PR Review: fix(batch-jobs): the Videos row counts every video we hold, by platform (#3475)

## Summary

Automated review (#648) for PR #3480 on `fix/3475-videos-row-by-platform`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/batch_jobs/batch_job_db.py`
- `tests/test_batch_job_stage_report_cohort.py`
- `web_app/src/pages/BatchJobStatusPage.tsx`
- `web_docs/docs/development/batch-jobs-stage-counts.md`

## CI Status

See the PR checks on `135f9d4cf30f`.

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
