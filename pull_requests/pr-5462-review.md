---
pr: 5462
branch: fix/5459-place-join-meeting
title: "fix(api): match a decision's place within its own meeting"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: github-actions
head_sha: 57b432e50e0e8c184085d89e382ba1cb9f6de342
verdict: approve
---

# PR Review: fix(api): match a decision's place within its own meeting

## Summary

Automated review (#648) for PR #5462 on `fix/5459-place-join-meeting`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/decisions.py`
- `api/routes/near_home.py`
- `dbt_project/models/intermediate/int_civic__item_signals.sql`
- `tests/test_place_join_same_meeting_5459.py`

## CI Status

See the PR checks on `57b432e50e0e`.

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
