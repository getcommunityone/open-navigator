---
pr: 4320
branch: fix/4306-ask-zip-not-address
title: "fix(web_app): ask for a ZIP or town, never a street address, and keep the sign-in token out of Google Analytics"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: Claude Code (agent, after the automated scan)
head_sha: 1daba2142dca60af6eb29481563097282ea8d851
verdict: approve-with-nits
---

# PR Review: fix(web_app): ask for a ZIP or town, never a street address, and keep the sign-in token out of Google Analytics

## Summary

Automated review (#648) for PR #4320 on `fix/4306-ask-zip-not-address`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/sign-in-analytics.check.mjs`
- `web_app/index.html`
- `web_app/src/components/AddressLookup.tsx`
- `web_app/src/components/LocationPickerDialog.tsx`
- `web_app/src/components/MoneyGameModal.tsx`
- `web_app/src/components/home/FindMyTown.tsx`
- `web_app/src/contexts/AuthContext.tsx`
- `web_app/src/lib/analytics.test.ts`
- `web_app/src/lib/analytics.ts`
- `web_app/src/pages/Settings.tsx`
- `web_app/src/pages/howitworks/guides.tsx`
- `web_app/src/utils/findMyTown.test.ts`
- `web_app/src/utils/findMyTown.ts`
- `web_app/src/utils/resolvePlace.ts`
- `web_docs/docs/development/analytics-events.md`
- `web_docs/docs/development/privacy-and-data-ethics.md`
- `web_docs/docs/development/site-map.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `1daba2142dca`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data: none added
- Personal data: the change removes collection. Street addresses are no longer asked for or sent from the town boxes, and the session token no longer reaches Google Analytics
- Destructive data changes: none

## Strengths

- The sign-in check was run in a real browser on `main` and on this branch: `main` sends the token to GA on both `sign_up` and `login`; the branch sends each event once and no token.
- The street address rule sits in `resolveQueryToChoices` as well as in the boxes, so a new caller gets it too.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

- If the app fails to start on a sign-in return, GA never loads for that page. That is the safe side.
- "123 Main St" is recognised by its house number; a street typed without one ("Main Street") is still looked up as a place name.
- `MoneyHook` in `HomeMoneyAndSnapshot.tsx` still says "Enter your address", but nothing renders it.

## Verdict

**approve-with-nits**
