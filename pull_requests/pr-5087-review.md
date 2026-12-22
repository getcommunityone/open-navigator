---
pr: 5087
branch: fix/5086-nickname-check-race
title: "fix(api): place search total is 0 for a nickname right after the API starts"
author: jcbowyer
reviewed_at: 2026-12-22
reviewer: github-actions
head_sha: 9813d8f34b8cc4fcfcdbc805ee57a41c1856f367
verdict: approve
---

# PR Review: fix(api): place search total is 0 for a nickname right after the API starts

## Summary

Automated review (#648) for PR #5087 on `fix/5086-nickname-check-race`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/search_postgres.py`
- `tests/test_api_search_place_nicknames_4425.py`

## CI Status

See the PR checks on `9813d8f34b8c`.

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
