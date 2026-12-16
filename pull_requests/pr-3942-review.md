---
pr: 3942
branch: fix/3902-running-shown-as-stopped
title: "fix(batch-jobs): a running job started outside the page no longer shows as stopped"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: e22c30c0fb07de04df61cafc832dad6e7f6b6bb2
verdict: approve
---

# PR Review: fix(batch-jobs): a running job started outside the page no longer shows as stopped

## Summary

Automated review (#648) for PR #3942 on `fix/3902-running-shown-as-stopped`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/batch_jobs.py`
- `tests/test_batch_job_started_outside_3902.py`
- `web_app/src/lib/launchVanished.test.ts`
- `web_app/src/lib/launchVanished.ts`
- `web_app/src/pages/BatchJobStatusPage.tsx`
- `web_docs/docs/development/batch-load-tab.md`

## CI Status

See the PR checks on `e22c30c0fb07`.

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
