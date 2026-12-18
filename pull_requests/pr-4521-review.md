---
pr: 4521
branch: fix/4485-money-moves-public-spending
title: "fix(api): Money Moves counts only approved public money items, with an \u24d8 (#4485)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 7ea919bfc30ca19a5a8296a43aac63ba47d1bbc4
verdict: approve
---

# PR Review: fix(api): Money Moves counts only approved public money items, with an ⓘ (#4485)

## Summary

Automated review (#648) for PR #4521 on `fix/4485-money-moves-public-spending`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/money_flow.py`
- `tests/test_api_money_flow_spending_4217.py`
- `web_app/src/components/FollowTheMoney.tsx`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/your-town-pages.md`

## CI Status

See the PR checks on `7ea919bfc30c`.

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
