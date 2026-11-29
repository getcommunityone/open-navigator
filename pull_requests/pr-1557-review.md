---
pr: 1557
branch: fix/1556-failure-grid-event-id
title: "fix(batch): failure grid returns 500 for analysis stages (integer event_id)"
author: jcbowyer
reviewed_at: 2026-11-29
reviewer: github-actions
head_sha: f8a7ed3947a819de480ff07dd37b767d142642e7
verdict: approve
---

# PR Review: fix(batch): failure grid returns 500 for analysis stages (integer event_id)

## Summary

Automated review (#648) for PR #1557 on `fix/1556-failure-grid-event-id`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/batch_jobs/failure_reasons.py`
- `tests/test_failure_grid_800.py`

## CI Status

See the PR checks on `f8a7ed3947a8`.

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
