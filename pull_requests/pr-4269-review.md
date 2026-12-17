---
pr: 4269
branch: feat/4254-shareable-county
title: "feat(web_app): make a county view and the money page shareable"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: fe78b833c52fe134021e34b179cdfb712a343a0f
verdict: approve
---

# PR Review: feat(web_app): make a county view and the money page shareable

## Summary

Automated review (#648) for PR #4269 on `feat/4254-shareable-county`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/MoneyGameModal.tsx`
- `web_app/src/components/home/HomeCandidateTopicCard.tsx`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/HomeStoryMap.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/stance/MapCountyOpen.test.tsx`
- `web_app/src/components/stance/MapCountyOpen.tsx`
- `web_app/src/components/stance/MapDrillBar.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/TopicCountyMap.tsx`
- `web_app/src/hooks/useMapDrill.ts`
- `web_app/src/utils/mapDrill.test.ts`
- `web_app/src/utils/mapDrill.ts`
- `web_docs/docs/development/analytics-events.md`
- `web_docs/docs/development/site-look-and-navigation.md`
- `web_docs/docs/development/site-map.md`

## CI Status

See the PR checks on `fe78b833c52f`.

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
