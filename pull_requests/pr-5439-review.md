---
pr: 5439
branch: feat/5438-bottom-nav
title: "feat(web_app): one bottom navigation bar on desktop and phone; header is logo and search"
author: jcbowyer
reviewed_at: 2026-12-26
reviewer: github-actions
head_sha: f81cd62e64397d05af4c24a79d20f957bdcaa128
verdict: approve-with-nits
---

# PR Review: feat(web_app): one bottom navigation bar on desktop and phone; header is logo and search

## Summary

Automated review (#648) for PR #5439 on `feat/5438-bottom-nav`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/pr-5430-review.md`
- `pull_requests/pr-5433-review.md`
- `web_app/src/App.tsx`
- `web_app/src/api/meetings.ts`
- `web_app/src/components/HeaderPlaceScope.test.tsx`
- `web_app/src/components/HeaderPlaceScope.tsx`
- `web_app/src/components/HeaderSearch.test.tsx`
- `web_app/src/components/HeaderSearch.tsx`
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
- `web_app/src/pages/MeetingChat.tsx`
- `web_app/src/pages/ReelsPage.test.tsx`
- …and 11 more

## CI Status

See the PR checks on `f81cd62e6439`.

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
