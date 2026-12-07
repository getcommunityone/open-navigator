---
pr: 2239
branch: feat/2233-one-map-layer
title: "feat(stories): one map layer at a time (comments, data center locations or cities), with sites on the national map"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 77ff967de6dc49239c80cceaa20a2f98811b730f
verdict: approve
---

# PR Review: feat(stories): one map layer at a time (comments, data center locations or cities), with sites on the national map

## Summary

Automated review (#648) for PR #2239 on `feat/2233-one-map-layer`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/main.py`
- `api/routes/data_center_site_points.py`
- `tests/test_api_data_center_site_points.py`
- `web_app/src/api/dataCenters.ts`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/stance/LayerSwitch.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/components/stance/TopicCountyMap.tsx`
- `web_app/src/components/stance/mapLayer.test.ts`
- `web_app/src/components/stance/mapLayer.ts`
- `web_app/src/components/stance/siteMarkers.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/TopicStory.tsx`
- `web_docs/docs/development/data-center-meeting-lean.md`

## CI Status

See the PR checks on `77ff967de6dc`.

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
