---
pr: 2132
branch: fix/2125-home-drill-zoom
title: "fix(home): state drill zooms the map in place, no loading flash (#2125)"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: cf8ab59760a9e50ede7bea4ae3b4a4f706dfa448
verdict: approve
---

# PR Review: fix(home): state drill zooms the map in place, no loading flash (#2125)

## Summary

Automated review (#648) for PR #2132 on `fix/2125-home-drill-zoom`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/pr-2132-review.md`
- `web_app/src/App.tsx`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/utils/heroZoom.test.ts`
- `web_app/src/utils/heroZoom.ts`
- `web_app/src/utils/storyRoutePreload.ts`

## CI Status

See the PR checks on `cf8ab59760a9`.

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
