---
pr: 3344
branch: fix/3343-batch-jobs-time-zone
title: "fix(batch-jobs): serve stage times in UTC so Chicago DB stamps aren't read as Eastern"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 6d056c3f22907d0798d52a8811b7a99fea3e9e09
verdict: approve
---

# PR Review: fix(batch-jobs): serve stage times in UTC so Chicago DB stamps aren't read as Eastern

## Summary

Automated review (#648) for PR #3344 on `fix/3343-batch-jobs-time-zone`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/batch_jobs/batch_job_db.py`
- `tests/test_batch_job_stage_report_cohort.py`
- `tests/test_batch_job_time_zone_3343.py`
- `web_docs/docs/development/batch-jobs-stage-counts.md`

## CI Status

See the PR checks on `6d056c3f2290`.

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
