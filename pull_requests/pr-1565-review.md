---
pr: 1565
branch: fix/1564-story-scope-before-data
title: "perf(stories): settle the story's level before fetching, warm it on the drill"
author: jcbowyer
reviewed_at: 2026-11-30
reviewer: github-actions
head_sha: a635425e2cd142a94a2f4e847f86bc60e9a35518
verdict: approve
---

# PR Review: perf(stories): settle the story's level before fetching, warm it on the drill

## Summary

Automated review (#648) for PR #1565 on `fix/1564-story-scope-before-data`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/hooks/useStoryScope.test.tsx`
- `web_app/src/hooks/useStoryScope.ts`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/styles/stance.css`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `a635425e2cd1`.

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
