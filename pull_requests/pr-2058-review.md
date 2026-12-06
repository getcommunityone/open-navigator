---
pr: 2058
branch: fix/2056-doctext-disposable-dsn
title: "fix(tests): strip query params before splitting '/' in test_meetings_doctext disposable DSN guard"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: 0ca564d33e684e13f49aa093f729cef7dea776bd
verdict: approve
---

# PR Review: fix(tests): strip query params before splitting '/' in test_meetings_doctext disposable DSN guard

## Summary

Automated review (#648) for PR #2058 on `fix/2056-doctext-disposable-dsn`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/tests/test_meetings_doctext.py`

## CI Status

See the PR checks on `0ca564d33e68`.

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
