---
pr: 5635
branch: feat/5631-map-places-pins
title: "feat(web_app): places are cluster pins under each topic, and the maps have plain titles (#5631)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: 1a48aba6a5d75635cc0ecd4678c41ced22c9c268
verdict: approve
---

# PR Review: feat(web_app): places are cluster pins under each topic, and the maps have plain titles (#5631)

## Summary

Automated review (#648) for PR #5635 on `feat/5631-map-places-pins`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/assets/5635/cam-al.png`
- `pull_requests/assets/5635/sites-us-phone.png`
- `pull_requests/assets/5635/sites-us.png`
- `pull_requests/assets/5635/topic-us.png`
- `web_app/src/components/explorer/CameraLocations.tsx`
- `web_app/src/components/explorer/ExplorerMapLayout.tsx`
- `web_app/src/components/explorer/MapKindSwitch.test.tsx`
- `web_app/src/components/explorer/MapKindSwitch.tsx`
- `web_app/src/components/explorer/MeetingFigures.test.tsx`
- `web_app/src/components/explorer/MeetingTopicView.test.tsx`
- `web_app/src/components/explorer/MeetingTopicView.tsx`
- `web_app/src/components/explorer/MeetingTopicsGroup.tsx`
- `web_app/src/components/explorer/PlacesMapView.test.tsx`
- `web_app/src/components/explorer/PlacesMapView.tsx`
- `web_app/src/components/explorer/SmallScreenTopics.test.tsx`
- `web_app/src/components/explorer/SmallScreenTopics.tsx`
- `web_app/src/components/explorer/placesMaps.test.ts`
- `web_app/src/components/explorer/placesMaps.ts`
- `web_app/src/components/explorer/usePlacesData.ts`
- `web_app/src/lib/mapPopup.test.ts`
- `web_app/src/lib/mapPopup.ts`
- `web_app/src/lib/placePopup.ts`
- `web_app/src/pages/CensusDrilldownMapPage.tsx`
- `web_app/src/utils/meetingMapTitle.test.ts`
- `web_app/src/utils/meetingMapTitle.ts`
- `web_app/src/utils/meetingMeasures.ts`
- `web_app/src/utils/meetingTopics.ts`
- `web_docs/docs/development/top-navigation-decision.md`
- `web_docs/docs/guides/data-explorer-matrix-map.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `1a48aba6a5d7`.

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
