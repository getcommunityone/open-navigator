---
pr: 2251
branch: fix/2250-worker-healthcheck
title: "fix(api): give workers a 60 s health check so load doesn't kill them mid-request"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: e716dab5e3ea80dc0e4c551fb8e97803d1df5f4f
verdict: approve
---

# PR Review: fix(api): give workers a 60 s health check so load doesn't kill them mid-request

## Summary

Automated review (#648) for PR #2251 on `fix/2250-worker-healthcheck`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `main.py`
- `packages/core/config/settings.py`
- `tests/test_api_worker_healthcheck_2250.py`
- `web_docs/docs/development/database-setup.md`

## CI Status

See the PR checks on `e716dab5e3ea`.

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
