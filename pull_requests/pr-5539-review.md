---
pr: 5539
branch: feat/5538-maps-page
title: "feat(maps): the Maps page in the new design, with the places listed in order"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: 4d8a924b6708f7e12a7538daf98469fecd14b22a
verdict: request-changes
---

# PR Review: feat(maps): the Maps page in the new design, with the places listed in order

## Summary

Automated review (#648) for PR #5539 on `feat/5538-maps-page`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/assets/5539/computer.png`
- `pull_requests/assets/5539/phone.png`
- `web_app/src/components/CensusDrilldownStage.tsx`
- `web_app/src/components/CensusMapLeftRail.tsx`
- `web_app/src/components/CensusMapLegends.test.tsx`
- `web_app/src/components/CensusMapLegends.tsx`
- `web_app/src/components/CensusMetricBrowserPanel.tsx`
- `web_app/src/components/DataExplorerLayout.tsx`
- `web_app/src/components/KpiSparkline.tsx`
- `web_app/src/components/explorer/CameraLocations.tsx`
- `web_app/src/components/explorer/ExplorerMapLayout.tsx`
- `web_app/src/components/explorer/MapKindSwitch.tsx`
- `web_app/src/components/explorer/MapPickers.test.tsx`
- `web_app/src/components/explorer/MapPickers.tsx`
- `web_app/src/components/explorer/MapStatusBar.tsx`
- `web_app/src/components/explorer/MeetingFigures.tsx`
- `web_app/src/components/explorer/MeetingTopicView.test.tsx`
- `web_app/src/components/explorer/MeetingTopicView.tsx`
- `web_app/src/components/explorer/MeetingTopicsGroup.tsx`
- `web_app/src/components/explorer/MeetingTrend.tsx`
- `web_app/src/components/explorer/RankedPlaces.test.tsx`
- `web_app/src/components/explorer/RankedPlaces.tsx`
- `web_app/src/components/explorer/SmallScreenTopics.tsx`
- `web_app/src/components/explorer/TopPlaces.tsx`
- `web_app/src/pages/CensusDrilldownMapPage.source.test.ts`
- `web_app/src/pages/CensusDrilldownMapPage.tsx`
- `web_app/src/utils/censusDataDictionary.ts`
- `web_app/src/utils/censusMapTransforms.ramp.test.ts`
- `web_app/src/utils/censusMapTransforms.ts`
- `web_app/src/utils/rankedPlaces.test.ts`
- `web_app/src/utils/rankedPlaces.ts`
- `web_docs/docs/development/site-map.md`
- `web_docs/docs/development/top-navigation-decision.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `4d8a924b6708`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- (blocked on scan findings below)

## Findings

### 🔴 Blocking (Critical)

- Possible hard-coded financial figure in a served path (No Fabricated Data).

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**request-changes**
