---
pr: 5430
branch: feat/5429-feed-home-maps
title: "feat(web_app): home is a feed with followed topics, and the map moves to Maps"
author: jcbowyer
reviewed_at: 2026-12-26
reviewer: github-actions
head_sha: 3871df99ea889c1695333256f58b24d31670567b
verdict: approve
---

# PR Review: feat(web_app): home is a feed with followed topics, and the map moves to Maps

## Summary

Automated review (#648) for PR #5430 on `feat/5429-feed-home-maps`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/App.tsx`
- `web_app/src/api/meetings.ts`
- `web_app/src/components/HeaderPlaceScope.test.tsx`
- `web_app/src/components/PhoneNav.css`
- `web_app/src/components/PhoneNav.tsx`
- `web_app/src/components/PlaceScopeToggle.test.tsx`
- `web_app/src/components/PlaceScopeToggle.tsx`
- `web_app/src/components/SiteHeader.profileMenu.test.ts`
- `web_app/src/components/SiteHeader.test.tsx`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/components/feed/Feed.test.tsx`
- `web_app/src/components/feed/Feed.tsx`
- `web_app/src/components/feed/FeedPostCard.tsx`
- `web_app/src/components/feed/FeedRails.tsx`
- `web_app/src/components/feed/TaxBillCard.tsx`
- `web_app/src/components/feed/posts.test.ts`
- `web_app/src/components/feed/posts.ts`
- `web_app/src/components/feed/useReaderFollows.ts`
- `web_app/src/components/home/FindMyTown.tsx`
- `web_app/src/components/home/HomeHero.tsx`
- `web_app/src/components/home/NationalDataStories.tsx`
- `web_app/src/components/place/MeetingHighlights.tsx`
- `web_app/src/data/seo/routes.json`
- `web_app/src/hooks/useSectionReached.ts`
- `web_app/src/pages/HomeV9.sectionOrder.test.ts`
- `web_app/src/pages/HomeV9.tsx`
- `web_app/src/pages/MapsPage.test.tsx`
- `web_app/src/pages/MapsPage.tsx`
- `web_app/src/utils/feed.test.ts`
- `web_app/src/utils/feed.ts`
- `web_app/src/utils/homeSections.ts`
- `web_app/src/utils/navActive.test.ts`
- `web_app/src/utils/navActive.ts`
- `web_app/src/utils/storyNav.ts`
- `web_docs/docs/development/top-navigation-decision.md`

## CI Status

See the PR checks on `3871df99ea88`.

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
