---
pr: 4236
branch: feat/4224-dollar-a-year
title: "feat(web_app): ask for $1 a year after an action, through Zeffy or PayPal"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 88ec6feab81e3fcefaba278cb377d4882162b2c4
verdict: approve
---

# PR Review: feat(web_app): ask for $1 a year after an action, through Zeffy or PayPal

## Summary

Automated review (#648) for PR #4236 on `feat/4224-dollar-a-year`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/actions/DollarAsk.test.tsx`
- `web_app/src/components/actions/DollarAsk.tsx`
- `web_app/src/components/actions/GiveLine.test.tsx`
- `web_app/src/components/actions/GiveLine.tsx`
- `web_app/src/components/actions/MeetingActions.css`
- `web_app/src/lib/analytics.ts`
- `web_docs/docs/development/analytics-events.md`
- `web_docs/docs/development/donations.md`
- `web_docs/docs/development/take-action.md`

## CI Status

See the PR checks on `88ec6feab81e`.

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
