---
pr: 5289
branch: feat/5286-explorer-meeting-topics
title: "feat(web_app): meeting topics, questions and camera locations on the data explorer map"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: github-actions
head_sha: 71cc2621f68bc3a74f01dbca2bd7ff974184351f
verdict: approve
---

# PR Review: feat(web_app): meeting topics, questions and camera locations on the data explorer map

## Summary

Automated review (#648) for PR #5289 on `feat/5286-explorer-meeting-topics`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/pr-5289-review.md`
- `web_app/src/api/rankings.ts`
- `web_app/src/components/CensusMetricBrowserPanel.tsx`
- `web_app/src/components/KpiSparkline.tsx`
- `web_app/src/components/explorer/CameraLocations.tsx`
- `web_app/src/components/explorer/ExplorerMapLayout.tsx`
- `web_app/src/components/explorer/MeetingFigures.test.tsx`
- `web_app/src/components/explorer/MeetingFigures.tsx`
- `web_app/src/components/explorer/MeetingTopicView.tsx`
- `web_app/src/components/explorer/MeetingTopicsGroup.tsx`
- `web_app/src/components/explorer/MeetingTrend.tsx`
- `web_app/src/components/explorer/TopPlaces.test.ts`
- `web_app/src/components/explorer/TopPlaces.tsx`
- `web_app/src/pages/CensusDrilldownMapPage.tsx`
- `web_app/src/utils/meetingMeasures.ts`
- `web_app/src/utils/meetingTopics.ts`
- `web_docs/docs/guides/data-explorer-matrix-map.md`

## CI Status

See the PR checks on `71cc2621f68b`.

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
