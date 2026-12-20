---
pr: 4907
branch: feat/4904-ntfy-screenshots-batches
title: "feat(ops): Research Forge-style ntfy alerts with screenshots, daily brief, and city batch load coordinator"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: github-actions
head_sha: 432f51a7cad51da1825f4a40d0ab1d16f3d4a902
verdict: approve
---

# PR Review: feat(ops): Research Forge-style ntfy alerts with screenshots, daily brief, and city batch load coordinator

## Summary

Automated review (#648) for PR #4907 on `feat/4904-ntfy-screenshots-batches`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/core-lib/src/core_lib/notify/daily_brief.py`
- `packages/core-lib/src/core_lib/notify/ntfy.py`
- `packages/core-lib/src/core_lib/notify/screenshot.py`
- `packages/core-lib/systemd/ntfy-daily-brief.service`
- `packages/core-lib/systemd/ntfy-daily-brief.timer`
- `packages/core-lib/tests/test_ntfy_4904.py`
- `packages/hosting/src/hosting/city_batch_load.py`
- `packages/hosting/tests/test_city_batch_load_4904.py`
- `web_docs/docs/development/job-alerts.md`
- `web_docs/docs/development/start-all.md`

## CI Status

See the PR checks on `432f51a7cad5`.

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
