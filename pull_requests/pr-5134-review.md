---
pr: 5134
branch: fix/5131-your-town-nav-consistency
title: "fix(town): make Your Town navigation, labels, tabs, and Coming up cards consistent"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: github-actions
head_sha: eb3fb24223c4a0363a59bd81b201718ecb5c0a75
verdict: approve
---

# PR Review: fix(town): make Your Town navigation, labels, tabs, and Coming up cards consistent

## Summary

Automated review (#648) for PR #5134 on `fix/5131-your-town-nav-consistency`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/HeaderPlaceScope.test.tsx`
- `web_app/src/components/HeaderPlaceScope.tsx`
- `web_app/src/components/home/HomeYourTown.test.tsx`
- `web_app/src/components/home/HomeYourTown.tsx`
- `web_app/src/lib/pageClose.test.ts`
- `web_app/src/lib/pageClose.ts`
- `web_app/src/pages/town/TownFrontPage.tsx`
- `web_app/src/pages/town/TownLayout.tsx`
- `web_app/src/pages/town/town.test.tsx`
- `web_app/src/utils/headerPlace.ts`
- `web_app/src/utils/headerPlacePhone.test.ts`
- `web_app/src/utils/townPaths.ts`
- `web_docs/docs/development/site-look-and-navigation.md`
- `web_docs/docs/development/top-navigation-decision.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `eb3fb24223c4`.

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
