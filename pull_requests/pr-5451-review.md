---
pr: 5451
branch: feat/5449-nav-search-header
title: "feat(web_app): home feed, Reels, new menu, location button and search by type"
author: jcbowyer
reviewed_at: 2026-12-27
reviewer: github-actions
head_sha: 4eb6ce530fa5e2327df9e14ab7889d8519db8b66
verdict: approve-with-nits
---

# PR Review: feat(web_app): home feed, Reels, new menu, location button and search by type

## Summary

Automated review (#648) for PR #5451 on `feat/5449-nav-search-header`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/pr-5430-review.md`
- `pull_requests/pr-5433-review.md`
- `pull_requests/pr-5439-review.md`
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
- `web_app/src/components/search/SearchPanel.tsx`
- `web_app/src/data/seo/routes.json`
- `web_app/src/hooks/useSearchSuggestions.ts`
- `web_app/src/hooks/useSectionReached.ts`
- `web_app/src/lib/youtubeEmbed.ts`
- `web_app/src/pages/HomeV9.sectionOrder.test.ts`
- `web_app/src/pages/HomeV9.tsx`
- `web_app/src/pages/MapsPage.test.tsx`
- …and 17 more

## CI Status

See the PR checks on `4eb6ce530fa5`.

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
