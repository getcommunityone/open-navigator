---
pr: 5873
branch: fix/5668-jobs-checkout-cut-off-update
title: "fix(core-lib): a jobs checkout cut off by a restart is put right"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 28bc83f929fe3848398f36ed89ce67f6c4b926c4
verdict: approve
---

# PR Review: fix(core-lib): a jobs checkout cut off by a restart is put right

## Summary

Automated review (#648) for PR #5873 on `fix/5668-jobs-checkout-cut-off-update`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/core-lib/src/core_lib/jobs_checkout.py`
- `packages/core-lib/tests/test_jobs_checkout_cut_off_5668.py`
- `web_docs/docs/development/job-alerts.md`
- `web_docs/docs/development/start-all.md`

## CI Status

See the PR checks on `28bc83f929fe`.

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
