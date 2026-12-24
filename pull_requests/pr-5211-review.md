---
pr: 5211
branch: feat/5205-two-mode-header
title: "feat(nav): one Your Town | National switch and Search in the header, no Data Stories link (#5205)"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: 487dda1110643b4ac37d29689398a6e7b9028bcc
verdict: approve
---

# PR Review: feat(nav): one Your Town | National switch and Search in the header, no Data Stories link (#5205)

## Summary

Automated review (#648) for PR #5211 on `feat/5205-two-mode-header`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/home-link.check.mjs`
- `web_app/e2e/phone-place-header.check.mjs`
- `web_app/src/components/HeaderPlaceScope.test.tsx`
- `web_app/src/components/HeaderPlaceScope.tsx`
- `web_app/src/components/PhoneNav.tsx`
- `web_app/src/components/PlaceScopeToggle.test.tsx`
- `web_app/src/components/PlaceScopeToggle.tsx`
- `web_app/src/components/SiteHeader.profileMenu.test.ts`
- `web_app/src/components/SiteHeader.test.tsx`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/components/home/HomeCandidateTopicCard.tsx`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/stance/MapDrillBar.test.tsx`
- `web_app/src/components/stance/MapDrillBar.tsx`
- `web_app/src/utils/drillSetsPlace.test.ts`
- `web_app/src/utils/headerModes.test.ts`
- `web_app/src/utils/headerPlace.test.ts`
- `web_app/src/utils/headerPlace.ts`
- `web_app/src/utils/headerPlacePhone.test.ts`
- `web_app/src/utils/placeResetsMapDrill.test.ts`
- `web_docs/docs/development/site-look-and-navigation.md`
- `web_docs/docs/development/site-map.md`
- `web_docs/docs/development/top-navigation-decision.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `487dda111064`.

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
