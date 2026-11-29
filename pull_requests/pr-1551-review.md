---
pr: 1551
branch: fix/1550-home-state-zoom
title: "fix(home): replace the hero particle flight with a Data Explorer state zoom"
author: jcbowyer
reviewed_at: 2026-11-29
reviewer: github-actions
head_sha: 7eda8319405c084c441938b4573579b73dd4397a
verdict: approve
---

# PR Review: fix(home): replace the hero particle flight with a Data Explorer state zoom

## Summary

Automated review (#648) for PR #1551 on `fix/1550-home-state-zoom`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/hero-topic-switch.check.mjs`
- `web_app/src/components/HeaderPlaceScope.tsx`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeOutcomesScroller.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/useHeroStateZoom.ts`
- `web_app/src/components/stance/StoryClose.tsx`
- `web_app/src/components/stance/useProgressiveCount.ts`
- `web_app/src/hooks/usePlacePick.ts`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/styles/story-actions.css`
- `web_app/src/utils/heroZoom.test.ts`
- `web_app/src/utils/heroZoom.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `7eda8319405c`.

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
