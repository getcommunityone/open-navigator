---
pr: 2380
branch: feat/2378-api-ready-route
title: "feat(api): /api/ready fails when the serving database can't answer"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 5ebffbe12bd96dc475252ae08ee4337630912d42
verdict: approve
---

# PR Review: feat(api): /api/ready fails when the serving database can't answer

## Summary

Automated review (#648) for PR #2380 on `feat/2378-api-ready-route`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `tests/test_api_ready_2378.py`
- `web_docs/docs/deployment/neon-deployment.md`
- `web_docs/docs/development/rate-limits.md`

## CI Status

See the PR checks on `5ebffbe12bd9`.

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
