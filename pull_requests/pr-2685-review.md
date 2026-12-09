---
pr: 2685
branch: feat/2675-shelter-map-layer
title: "feat(stories): a clustered shelter locations layer on the homelessness map"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: a5d57ea5df56c51e09e1115674c9e62b495e12af
verdict: approve
---

# PR Review: feat(stories): a clustered shelter locations layer on the homelessness map

## Summary

Automated review (#648) for PR #2685 on `feat/2675-shelter-map-layer`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/homeless_resources.py`
- `tests/test_api_shelter_points.py`
- `web_app/src/api/shelters.ts`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/stance/LayerSwitch.test.tsx`
- `web_app/src/components/stance/LayerSwitch.tsx`
- `web_app/src/components/stance/SiteCard.test.tsx`
- `web_app/src/components/stance/SiteCard.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/components/stance/TopicCountyMap.tsx`
- `web_app/src/components/stance/mapLayer.test.ts`
- `web_app/src/components/stance/mapLayer.ts`
- `web_app/src/components/stance/siteMarkers.test.ts`
- `web_app/src/components/stance/siteMarkers.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/TopicStory.tsx`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `a5d57ea5df56`.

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
