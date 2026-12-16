---
pr: 4107
branch: feat/3978-venues-layer
title: "feat(map): music venues and parks as a locations layer on the Entertainment map"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: 09cd84f6acf34b0b05269f4ba1b10ab809fd8dab
verdict: approve
---

# PR Review: feat(map): music venues and parks as a locations layer on the Entertainment map

## Summary

Automated review (#648) for PR #4107 on `feat/3978-venues-layer`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/api/entertainmentLocations.ts`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/topicMapProps.tsx`
- `web_app/src/components/stance/AreaBasemap.tsx`
- `web_app/src/components/stance/LayerSwitch.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/components/stance/TopicCountyMap.tsx`
- `web_app/src/components/stance/VenueClusterMap.tsx`
- `web_app/src/components/stance/VenueLayerFrame.tsx`
- `web_app/src/components/stance/mapLayer.ts`
- `web_app/src/components/stance/stateAtlas.ts`
- `web_app/src/components/stance/venueColor.ts`
- `web_app/src/components/stance/venueLayer.test.tsx`
- `web_app/src/lib/venuePopup.ts`
- `web_app/src/pages/TopicStory.tsx`
- `web_docs/docs/development/entertainment-locations-layer.md`

## CI Status

See the PR checks on `09cd84f6acf3`.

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
