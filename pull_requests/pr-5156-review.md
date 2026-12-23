---
pr: 5156
branch: fix/5152-council-seats-only
title: "fix(bodies): only titles that hold a council seat make a council member"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: github-actions
head_sha: 3bc60608fc278b75e832f491288cb56e69feef97
verdict: approve
---

# PR Review: fix(bodies): only titles that hold a council seat make a council member

## Summary

Automated review (#648) for PR #5156 on `fix/5152-council-seats-only`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/body_membership.sql`
- `dbt_project/models/intermediate/int_body_member__candidate.sql`
- `dbt_project/tests/assert_council_member_is_not_staff_5152.sql`
- `tests/db/test_holds_governing_seat_5152.py`
- `web_docs/docs/development/governing-bodies.md`

## CI Status

See the PR checks on `3bc60608fc27`.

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
