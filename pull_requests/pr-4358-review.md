---
pr: 4358
branch: fix/4176-backend-tests-crash
title: "fix(ci): start every test with database tracing off"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: cc94af53397bf58f334968da886beb97a9c5c78a
verdict: approve
---

# PR Review: fix(ci): start every test with database tracing off

## Summary

Automated review (#648) for PR #4358 on `fix/4176-backend-tests-crash`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `conftest.py`
- `tests/test_telemetry_db.py`

## CI Status

See the PR checks on `cc94af53397b`.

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
