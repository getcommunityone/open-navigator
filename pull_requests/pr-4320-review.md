---
pr: 4320
branch: fix/4306-ask-zip-not-address
title: "fix(web_app): ask for a ZIP or town, never a street address, and keep the sign-in token out of Google Analytics"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 1daba2142dca60af6eb29481563097282ea8d851
verdict: approve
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
