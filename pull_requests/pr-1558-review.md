---
pr: 1558
branch: fix/1552-fast-straight-drill
title: "fix(stories): zoom the map on screen straight into the clicked place, then switch"
author: jcbowyer
reviewed_at: 2026-11-29
reviewer: github-actions
head_sha: 953159e9978208f2665686b574b22d01bd8c0038
verdict: approve
---

# PR Review: fix(stories): zoom the map on screen straight into the clicked place, then switch

## Summary

Automated review (#648) for PR #1558 on `fix/1552-fast-straight-drill`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/useHeroStateZoom.ts`
- `web_app/src/components/stance/MapBox.tsx`
- `web_app/src/components/stance/MapDrill.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/StoryDotMap.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/components/stance/useMapZoom.ts`
- `web_app/src/styles/stance.css`
- `web_app/src/styles/story-actions.css`
- `web_app/src/utils/heroZoom.test.ts`
- `web_app/src/utils/heroZoom.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `953159e99782`.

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
