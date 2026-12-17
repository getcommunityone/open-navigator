---
pr: 4341
branch: fix/4339-ask-only-in-alabama
title: "fix(web_app): ask for gifts only in states where we may"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 2477f27e3dac2a9450cb78d9411b76f66c848835
verdict: approve
---

# PR Review: fix(web_app): ask for gifts only in states where we may

## Summary

Automated review (#648) for PR #4341 on `fix/4339-ask-only-in-alabama`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/GetInvolved.test.tsx`
- `web_app/src/components/GetInvolved.tsx`
- `web_app/src/components/actions/DollarAsk.test.tsx`
- `web_app/src/components/actions/DollarAsk.tsx`
- `web_app/src/contexts/LocationContext.tsx`
- `web_app/src/utils/givingStates.test.ts`
- `web_app/src/utils/givingStates.ts`
- `web_docs/docs/development/donations.md`
- `web_docs/docs/development/nonprofit-law-and-neutrality.md`
- `web_docs/docs/guides/starting-a-nonprofit.md`

## CI Status

See the PR checks on `2477f27e3dac`.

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
