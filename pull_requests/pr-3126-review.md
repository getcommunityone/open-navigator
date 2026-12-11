---
pr: 3126
branch: fix/3107-home-kpis-left-panel
title: "fix(home): drilled state uses the national compact side panel, map counts move into the left panel"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: e0195c72fa93aefc0ef71351c2d7264e326cb78a
verdict: approve
---

# PR Review: fix(home): drilled state uses the national compact side panel, map counts move into the left panel

## Summary

Automated review (#648) for PR #3126 on `fix/3107-home-kpis-left-panel`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/HomeCandidateTopicCard.tsx`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeOutcomesScroller.css`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/home/MapMeetingKpis.test.tsx`
- `web_app/src/components/home/MapMeetingKpis.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/calloutPlacement.test.tsx`
- `web_app/src/components/home/calloutPlacement.ts`
- `web_app/src/components/home/topicMapProps.test.tsx`
- `web_app/src/components/home/topicMapProps.tsx`
- `web_docs/docs/development/site-look-and-navigation.md`

## CI Status

See the PR checks on `e0195c72fa93`.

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
