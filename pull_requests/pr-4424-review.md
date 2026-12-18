---
pr: 4424
branch: fix/4422-meeting-dates-day-early
title: "fix(web_app): meeting dates show a day early in US time zones (#4422)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 151e9654853da9f9b14de8a2c75b97ddebc62553
verdict: approve
---

# PR Review: fix(web_app): meeting dates show a day early in US time zones (#4422)

## Summary

Automated review (#648) for PR #4424 on `fix/4422-meeting-dates-day-early`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/lib/dates.test.ts`
- `web_app/src/lib/dates.ts`
- `web_app/src/pages/BillDetail.tsx`
- `web_app/src/pages/DecisionDetail.tsx`
- `web_app/src/pages/EventBillDetail.tsx`
- `web_app/src/pages/PolicyMap.tsx`

## CI Status

See the PR checks on `151e9654853d`.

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
