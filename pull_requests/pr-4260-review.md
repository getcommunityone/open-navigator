---
pr: 4260
branch: feat/4138-three-doors
title: "feat(web_app): open Your Town, Data Stories and Search from the header, and make home find your town"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: bab01d4118a93bd492a52e043d2e23dcd8c39688
verdict: approve-with-nits
---

# PR Review: feat(web_app): open Your Town, Data Stories and Search from the header, and make home find your town

## Summary

Automated review (#648) for PR #4260 on `feat/4138-three-doors`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/home-link.check.mjs`
- `web_app/e2e/phone-place-header.check.mjs`
- `web_app/src/components/PageClose.tsx`
- `web_app/src/components/PhoneNav.css`
- `web_app/src/components/PhoneNav.tsx`
- `web_app/src/components/SiteFooter.tsx`
- `web_app/src/components/SiteHeader.profileMenu.test.ts`
- `web_app/src/components/SiteHeader.revealSelected.test.ts`
- `web_app/src/components/SiteHeader.test.tsx`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/components/footerLinks.ts`
- `web_app/src/components/home/FindMyTown.tsx`
- `web_app/src/components/home/HomeCandidateTopicCard.tsx`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeDoor.tsx`
- `web_app/src/components/home/HomeHero.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/home/HomeYourTown.tsx`
- `web_app/src/components/loading/loadingKit.guard.test.ts`
- `web_app/src/components/place/MeetingHighlights.tsx`
- `web_app/src/components/search/SearchBrowse.tsx`
- `web_app/src/contexts/LocationContext.tsx`
- `web_app/src/pages/About.tsx`
- `web_app/src/pages/CensusDrilldownMapPage.tsx`
- `web_app/src/pages/HomeV9.sectionOrder.test.ts`
- `web_app/src/pages/HomeV9.tsx`
- `web_app/src/pages/UnifiedSearch.tsx`
- `web_app/src/pages/town/TownFrontPage.tsx`
- `web_app/src/pages/town/YourTown.tsx`
- `web_app/src/pages/town/town.test.tsx`
- `web_app/src/utils/findMyTown.test.ts`
- `web_app/src/utils/findMyTown.ts`
- `web_app/src/utils/homeSections.ts`
- `web_app/src/utils/homeTopic.test.ts`
- `web_app/src/utils/homeTopic.ts`
- `web_app/src/utils/navActive.test.ts`
- `web_app/src/utils/navActive.ts`
- `web_docs/docs/development/site-look-and-navigation.md`
- `web_docs/docs/development/site-map.md`
- `web_docs/docs/development/top-navigation-decision.md`
- …and 1 more

## CI Status

See the PR checks on `bab01d4118a9`.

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

**approve-with-nits**
