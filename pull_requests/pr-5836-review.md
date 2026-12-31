---
pr: 5836
branch: fix/5710-topic-map-your-towns
title: "feat(reels): the Topic map is about the reader's own towns, with a pill for each (#5710)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: d3e835c316b414a9a8854680e5d00e2b5043c947
verdict: approve
---

# PR Review: feat(reels): the Topic map is about the reader's own towns, with a pill for each (#5710)

## Summary

Automated review (#648) for PR #5836 on `fix/5710-topic-map-your-towns`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/reel_map.py`
- `api/routes/reels.py`
- `tests/test_api_reel_map_5525.py`
- `tests/test_api_reels_topic_clips_5698.py`
- `web_app/src/api/reelMap.ts`
- `web_app/src/api/reels.ts`
- `web_app/src/components/reels/ReelStage.topicClip.test.tsx`
- `web_app/src/components/reels/TownPills.tsx`
- `web_app/src/components/reels/map/AllFilter.tsx`
- `web_app/src/components/reels/map/AllTowns.tsx`
- `web_app/src/components/reels/map/MomentRow.tsx`
- `web_app/src/components/reels/map/OfficialsTab.tsx`
- `web_app/src/components/reels/map/PlacesTab.tsx`
- `web_app/src/components/reels/map/TopicMap.tsx`
- `web_app/src/components/reels/map/TownView.tsx`
- `web_app/src/components/reels/map/topicMap.test.tsx`
- `web_app/src/components/reels/map/townPills.test.tsx`
- `web_app/src/components/reels/map/useReelsOverview.ts`
- `web_app/src/components/reels/reelSwipe.test.tsx`
- `web_app/src/components/reels/useMeetingMap.ts`
- `web_app/src/components/reels/useReels.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/ReelsPage.choice.test.tsx`
- `web_app/src/pages/ReelsPage.test.tsx`
- `web_app/src/pages/ReelsPage.tsx`
- `web_app/src/utils/reelChoice.test.ts`
- `web_app/src/utils/reelChoice.ts`
- `web_app/src/utils/reelMap.test.ts`
- `web_app/src/utils/reelMap.ts`
- `web_docs/docs/development/reels-design.md`

## CI Status

See the PR checks on `d3e835c316b4`.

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
