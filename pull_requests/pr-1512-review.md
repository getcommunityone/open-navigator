---
pr: 1512
branch: fix/1511-flight-fill
title: "fix(stories): fly every box to the landing and keep the place toggle in one motion"
author: jcbowyer
reviewed_at: 2026-11-28
reviewer: github-actions
head_sha: 37e9beca377e594020b3d360534a7198d0a22d45
verdict: approve
---

# PR Review: fix(stories): fly every box to the landing and keep the place toggle in one motion

## Summary

Automated review (#648) for PR #1512 on `fix/1511-flight-fill`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/HeaderPlaceScope.tsx`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/stance/BoxFlightProvider.tsx`
- `web_app/src/components/stance/MapSkeleton.css`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/StoryDotMap.tsx`
- `web_app/src/components/stance/storyCharts.css`
- `web_app/src/components/stance/useProgressiveCount.ts`
- `web_app/src/hooks/usePlacePick.ts`
- `web_app/src/utils/boxFlight.test.ts`
- `web_app/src/utils/boxFlight.ts`
- `web_app/src/utils/headerPlace.test.ts`
- `web_app/src/utils/headerPlace.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `37e9beca377e`.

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
