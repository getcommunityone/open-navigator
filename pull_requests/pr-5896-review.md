---
pr: 5896
branch: feat/5894-job-watch-failed-systemd-units
title: "feat(core-lib): alert in job-watch when a systemd user unit fails"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 4a61f7fbf82ebb080b527db91cb1f92c17e32487
verdict: approve
---

# PR Review: feat(core-lib): alert in job-watch when a systemd user unit fails

## Summary

Automated review (#648) for PR #5896 on `feat/5894-job-watch-failed-systemd-units`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/core-lib/src/core_lib/job_watch.py`
- `packages/core-lib/tests/test_job_watch_4344.py`
- `pull_requests/pr-5896-review.md`
- `web_docs/docs/development/job-alerts.md`

## CI Status

See the PR checks on `4a61f7fbf82e`.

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
