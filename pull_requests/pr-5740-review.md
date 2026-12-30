---
pr: 5740
branch: feat/5643-reels-swipe-and-pager
title: "feat(reels): swipeable cards, up and down buttons, and topic and date menus on the Topic map (#5643)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: d556f468c4d42a1276d4066ac7a4dffdd7600dc4
verdict: approve
---

# PR Review: feat(reels): swipeable cards, up and down buttons, and topic and date menus on the Topic map (#5643)

## Summary

Automated review (#648) for PR #5740 on `feat/5643-reels-swipe-and-pager`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/reel_map.py`
- `api/routes/reels.py`
- `pull_requests/assets/5643/map-topic-computer.jpg`
- `pull_requests/assets/5643/map-topic-phone.jpg`
- `pull_requests/assets/5643/reels-computer.jpg`
- `pull_requests/assets/5643/swipe-right-phone.jpg`
- `tests/test_api_reels_choice_5589.py`
- `tests/test_api_reels_topic_clips_5698.py`
- `web_app/src/api/reelMap.ts`
- `web_app/src/api/reels.ts`
- `web_app/src/components/reels/ReelPager.tsx`
- `web_app/src/components/reels/ReelSearch.tsx`
- `web_app/src/components/reels/ReelStage.tsx`
- `web_app/src/components/reels/ReelSwipe.tsx`
- `web_app/src/components/reels/map/AllFilter.tsx`
- `web_app/src/components/reels/map/AllTowns.tsx`
- `web_app/src/components/reels/map/ThemeBubbles.tsx`
- `web_app/src/components/reels/map/TopicMap.tsx`
- `web_app/src/components/reels/map/TownsMap.tsx`
- `web_app/src/components/reels/map/useReelsOverview.ts`
- `web_app/src/components/reels/reelSwipe.css`
- `web_app/src/components/reels/reelSwipe.test.tsx`
- `web_app/src/components/reels/useCardSwipe.ts`
- `web_app/src/components/reels/useSheet.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/ReelsPage.tsx`
- `web_app/src/utils/reelChoice.test.ts`
- `web_app/src/utils/reelChoice.ts`
- `web_app/src/utils/reelMap.ts`
- `web_docs/docs/development/reels-design.md`

## CI Status

See the PR checks on `d556f468c4d4`.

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
