---
pr: 5301
branch: fix/5299-meeting-trend-and-small-screens
title: "fix(web_app): trend counts, panel scope, topic order and small screens on the meeting maps"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: github-actions
head_sha: c3e8e4f2e98220e6e4b5c34edd15b2d8992827e0
verdict: approve
---

# PR Review: fix(web_app): trend counts, panel scope, topic order and small screens on the meeting maps

## Summary

Automated review (#648) for PR #5301 on `fix/5299-meeting-trend-and-small-screens`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_timeline.py`
- `tests/test_api_topic_timeline.py`
- `web_app/src/components/CensusMetricBrowserPanel.tsx`
- `web_app/src/components/explorer/MeetingFigures.tsx`
- `web_app/src/components/explorer/MeetingTopicView.tsx`
- `web_app/src/components/explorer/MeetingTopicsGroup.tsx`
- `web_app/src/components/explorer/MeetingTrend.tsx`
- `web_app/src/components/explorer/SmallScreenTopics.test.tsx`
- `web_app/src/components/explorer/SmallScreenTopics.tsx`
- `web_app/src/components/explorer/TopPlaces.tsx`
- `web_app/src/pages/CensusDrilldownMapPage.tsx`
- `web_docs/docs/guides/data-explorer-matrix-map.md`

## CI Status

See the PR checks on `c3e8e4f2e982`.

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
