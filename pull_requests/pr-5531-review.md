---
pr: 5531
branch: feat/5525-reels-topic-map
title: "feat(reels): Topic map with Map, Officials, Topics and Timeline (#5525)"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: a0d8004710fd9f0b3c527d3fa5326c78e3f895f2
verdict: approve
---

# PR Review: feat(reels): Topic map with Map, Officials, Topics and Timeline (#5525)

## Summary

Automated review (#648) for PR #5531 on `feat/5525-reels-topic-map`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/main.py`
- `api/routes/reel_map.py`
- `api/routes/reels.py`
- `tests/test_api_reel_map_5525.py`
- `tests/test_api_reels_5432.py`
- `web_app/src/api/reelMap.ts`
- `web_app/src/api/reels.ts`
- `web_app/src/components/reels/ReelDetails.tsx`
- `web_app/src/components/reels/ReelStage.tsx`
- `web_app/src/components/reels/ReelsStrip.test.tsx`
- `web_app/src/components/reels/map/AllTowns.tsx`
- `web_app/src/components/reels/map/MomentRow.tsx`
- `web_app/src/components/reels/map/OfficialsTab.tsx`
- `web_app/src/components/reels/map/PlacesTab.tsx`
- `web_app/src/components/reels/map/StreetMap.tsx`
- `web_app/src/components/reels/map/ThemeBubbles.tsx`
- `web_app/src/components/reels/map/TimelineTab.tsx`
- `web_app/src/components/reels/map/TopicMap.tsx`
- `web_app/src/components/reels/map/TopicsTab.tsx`
- `web_app/src/components/reels/map/TownsMap.tsx`
- `web_app/src/components/reels/map/mapColors.ts`
- `web_app/src/components/reels/map/tabIcons.ts`
- `web_app/src/components/reels/map/topicMap.test.tsx`
- `web_app/src/components/reels/useSheet.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/ReelsPage.test.tsx`
- `web_app/src/pages/ReelsPage.tsx`
- `web_app/src/utils/reelMap.test.ts`
- `web_app/src/utils/reelMap.ts`
- `web_app/src/utils/reels.test.ts`
- `web_app/src/utils/reels.ts`
- `web_docs/docs/development/reels-design.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `a0d8004710fd`.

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
