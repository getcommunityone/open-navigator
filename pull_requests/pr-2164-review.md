---
pr: 2164
branch: fix/2125-story-handoff
title: "fix(stories): a steadier hand-off from the home map to the state story (#2125)"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: 4c2e432a1eb4b0163d7c6f695c295a9e42adb36b
verdict: approve
---

# PR Review: fix(stories): a steadier hand-off from the home map to the state story (#2125)

## Summary

Automated review (#648) for PR #2164 on `fix/2125-story-handoff`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/stance/MapSkeleton.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/StoryScreenFrame.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/components/stance/TopicCountyMap.tsx`
- `web_app/src/hooks/useStoryScope.test.tsx`
- `web_app/src/hooks/useStoryScope.ts`
- `web_app/src/styles/stance.css`
- `web_app/src/utils/dataStory.ts`
- `web_app/src/utils/placePhase.ts`

## CI Status

See the PR checks on `4c2e432a1eb4`.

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
