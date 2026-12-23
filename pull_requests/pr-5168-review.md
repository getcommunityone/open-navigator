---
pr: 5168
branch: feat/5166-nav-orientation-labels-controls
title: "feat(nav): clarify page orientation, unify section names, and remove duplicate nav controls"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: github-actions
head_sha: 878d2cb921cf17a5fd2d9d5ea451a5cb9b461689
verdict: approve
---

# PR Review: feat(nav): clarify page orientation, unify section names, and remove duplicate nav controls

## Summary

Automated review (#648) for PR #5168 on `feat/5166-nav-orientation-labels-controls`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/SiteFooter.test.tsx`
- `web_app/src/components/SiteFooter.tsx`
- `web_app/src/components/SiteHeader.test.tsx`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/components/footerLinks.ts`
- `web_app/src/components/home/HomeCandidateTopicCard.tsx`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeStoryTitle.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/home/TopicSelect.test.tsx`
- `web_app/src/components/place/StoryCard.css`
- `web_app/src/components/stance/MapDrillBar.test.tsx`
- `web_app/src/components/stance/MapDrillBar.tsx`
- `web_app/src/data/seo/routes.json`
- `web_app/src/pages/DataStories.test.tsx`
- `web_app/src/pages/DataStories.tsx`
- `web_app/src/pages/howitworks/HowItWorks.test.tsx`
- `web_app/src/pages/howitworks/HowItWorks.tsx`
- `web_app/src/pages/howitworks/HowItWorksGuide.tsx`
- `web_app/src/pages/howitworks/guides.tsx`
- `web_app/src/pages/town/TownFrontPage.tsx`
- `web_app/src/pages/town/TownLayout.tsx`
- `web_app/src/pages/town/YourTown.tsx`
- `web_app/src/pages/town/town.test.tsx`
- `web_app/src/utils/headerPlace.test.ts`
- `web_app/src/utils/headerPlace.ts`
- `web_app/src/utils/townPaths.ts`
- `web_docs/docs/development/site-look-and-navigation.md`
- `web_docs/docs/development/top-navigation-decision.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `878d2cb921cf`.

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
