---
pr: 5573
branch: feat/5572-donate-every-state
title: "feat(web_app): Donate shows in every state, through PayPal outside the seven where we may ask"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: 43e64788d71342d94f42ed2580a309b0d4cd5013
verdict: approve
---

# PR Review: feat(web_app): Donate shows in every state, through PayPal outside the seven where we may ask

## Summary

Automated review (#648) for PR #5573 on `feat/5572-donate-every-state`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/SiteFooter.test.tsx`
- `web_app/src/components/SiteFooter.tsx`
- `web_app/src/components/SiteHeader.test.tsx`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/hooks/useGiveHref.test.ts`
- `web_app/src/hooks/useGiveHref.ts`
- `web_app/src/utils/givingStates.ts`
- `web_docs/docs/development/donations.md`
- `web_docs/docs/development/nonprofit-law-and-neutrality.md`
- `web_docs/docs/development/top-navigation-decision.md`

## CI Status

See the PR checks on `43e64788d713`.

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
