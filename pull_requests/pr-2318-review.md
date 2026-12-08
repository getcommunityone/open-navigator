---
pr: 2318
branch: feat/2304-map-drill-in-place
title: "feat(stories): the story maps drill down in place like the Data explorer; the story is a separate link"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 9d984f0f933a1a8d475f01b684500d2cda05b750
verdict: approve
---

# PR Review: feat(stories): the story maps drill down in place like the Data explorer; the story is a separate link

## Summary

Automated review (#648) for PR #2318 on `feat/2304-map-drill-in-place`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/HomeCandidateTopicCard.tsx`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/stance/MapDrillBar.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/hooks/useMapDrill.ts`
- `web_app/src/utils/mapDrill.test.ts`
- `web_app/src/utils/mapDrill.ts`
- `web_docs/docs/development/data-center-meeting-lean.md`

## CI Status

See the PR checks on `9d984f0f933a`.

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
