---
pr: 3168
branch: fix/2175-scope-label-canonical-city
title: "fix(stories): the topic story's scope label uses the API's canonical scope.city"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: d2ce32ef837b35b2c30d96902abc20e25f362544
verdict: approve
---

# PR Review: fix(stories): the topic story's scope label uses the API's canonical scope.city

## Summary

Automated review (#648) for PR #3168 on `fix/2175-scope-label-canonical-city`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/stance/TimelineChart.tsx`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/utils/dataStory.ts`
- `web_app/src/utils/scopeCityLabel.test.ts`
- `web_docs/docs/development/story-charts-timeline-dumbbell.md`

## CI Status

See the PR checks on `d2ce32ef837b`.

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
