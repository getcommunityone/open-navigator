---
pr: 2036
branch: test/685-batch-jobs-stop-orphan-rows
title: "test(batch-jobs): cover Stop All clearing orphan running DB rows and queued launches"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: acf13134e0c12a3f52ef27c57b777b8922b33aec
verdict: approve
---

# PR Review: test(batch-jobs): cover Stop All clearing orphan running DB rows and queued launches

## Summary

Automated review (#648) for PR #2036 on `test/685-batch-jobs-stop-orphan-rows`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/batch_jobs.py`
- `tests/test_batch_job_stop_orphan_685.py`

## CI Status

See the PR checks on `acf13134e0c1`.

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
