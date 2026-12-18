---
pr: 4457
branch: cursor/fix-4217-money-moves-spending-c8ad
title: "fix(api): Money Moves counts only approved public spending (#4217)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: d7e5f8896481efff607e3d6e9ba6f2be48e79ac6
verdict: approve
---

# PR Review: fix(api): Money Moves counts only approved public spending (#4217)

## Summary

Automated review (#648) for PR #4457 on `cursor/fix-4217-money-moves-spending-c8ad`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/money_flow.py`
- `tests/test_api_money_flow_spending_4217.py`
- `web_app/src/components/FollowTheMoney.tsx`
- `web_app/src/pages/town/town.test.tsx`
- `web_docs/docs/development/your-town-pages.md`

## CI Status

See the PR checks on `d7e5f8896481`.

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
