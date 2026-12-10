---
pr: 2974
branch: feat/2960-health-center-layer
title: "feat(health): health center locations tab on the Access to health care map; map draws before quotes"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: 578224b4df4df0acadbf2403626e71e8121bf17a
verdict: approve
---

# PR Review: feat(health): health center locations tab on the Access to health care map; map draws before quotes

## Summary

Automated review (#648) for PR #2974 on `feat/2960-health-center-layer`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/main.py`
- `api/routes/health_center_points.py`
- `api/routes/topic_caption_facts.py`
- `api/routes/topics.py`
- `tests/test_api_health_center_points.py`
- `tests/test_api_story_map_quotes.py`
- `tests/test_api_topic_caption_facts.py`
- `web_app/src/api/healthCenters.ts`
- `web_app/src/components/home/HomeCandidateTopicCard.tsx`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/topicMapProps.tsx`
- `web_app/src/components/stance/HealthClusterMap.tsx`
- `web_app/src/components/stance/HealthLayerFrame.tsx`
- `web_app/src/components/stance/LayerSwitch.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/components/stance/TopicCountyMap.tsx`
- `web_app/src/components/stance/healthColor.ts`
- `web_app/src/components/stance/healthLayer.test.tsx`
- `web_app/src/components/stance/mapLayer.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/healthCenterPopup.ts`
- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/utils/heroPrefetch.ts`
- `web_docs/docs/data-sources/homeless-resources.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `578224b4df4d`.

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
