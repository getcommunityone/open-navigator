---
pr: 5433
branch: feat/5431-reels
title: "feat(web_app): Reels, short clips of meeting moments with swipe to follow or skip"
author: jcbowyer
reviewed_at: 2026-12-26
reviewer: github-actions
head_sha: d6653e95beb48906b85f0b348ed2db06c583a215
verdict: approve-with-nits
---

# PR Review: feat(web_app): Reels, short clips of meeting moments with swipe to follow or skip

## Summary

Automated review (#648) for PR #5433 on `feat/5431-reels`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/pr-5430-review.md`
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
- `web_app/src/components/reels/ReelStage.tsx`
- `web_app/src/components/reels/ReelsStrip.tsx`
- `web_app/src/components/reels/reelTopics.ts`
- `web_app/src/components/reels/useReels.ts`
- `web_app/src/data/seo/routes.json`
- `web_app/src/hooks/useSectionReached.ts`
- `web_app/src/lib/youtubeEmbed.ts`
- `web_app/src/pages/HomeV9.sectionOrder.test.ts`
- `web_app/src/pages/HomeV9.tsx`
- `web_app/src/pages/MapsPage.test.tsx`
- `web_app/src/pages/MapsPage.tsx`
- `web_app/src/pages/ReelsPage.test.tsx`
- `web_app/src/pages/ReelsPage.tsx`
- `web_app/src/utils/feed.test.ts`
- `web_app/src/utils/feed.ts`
- `web_app/src/utils/homeSections.ts`
- `web_app/src/utils/navActive.test.ts`
- …and 6 more

## CI Status

See the PR checks on `d6653e95beb4`.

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
