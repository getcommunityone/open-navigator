---
pr: 1783
branch: fix/1768-map-card-beside-map
title: "fix(stories): a map's hover card is drawn beside the map, at the lower left, never over it"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: a3782031b504e8dc7f408c52b90e7e6729957fb5
verdict: approve
---

# PR Review: fix(stories): a map's hover card is drawn beside the map, at the lower left, never over it

## Summary

Automated review (#648) for PR #1783 on `fix/1768-map-card-beside-map`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/map-card-place.check.mjs`
- `web_app/e2e/map-taps.check.mjs`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/stance/MapCardSlot.test.tsx`
- `web_app/src/components/stance/MapCardSlot.tsx`
- `web_app/src/components/stance/QuoteCard.css`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/StoryDotMap.tsx`
- `web_app/src/components/stance/StoryScreenFrame.tsx`
- `web_app/src/components/stance/countyCardCorner.test.tsx`
- `web_app/src/components/stance/countyCardCorner.ts`
- `web_app/src/styles/stance.css`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `a3782031b504`.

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
