---
pr: 1510
branch: feat/1509-story-screen-quality
title: "feat(stories): leave missing and all-green screens out of the story"
author: jcbowyer
reviewed_at: 2026-11-28
reviewer: github-actions
head_sha: e5dfb7e3e02a2c2466e9661723a4a337d1d74cdf
verdict: approve
---

# PR Review: feat(stories): leave missing and all-green screens out of the story

## Summary

Automated review (#648) for PR #1510 on `feat/1509-story-screen-quality`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/App.tsx`
- `web_app/src/components/DataExplorerLayout.tsx`
- `web_app/src/hooks/useStoryQualityReport.ts`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/pages/Settings.tsx`
- `web_app/src/pages/StoryQualityPage.tsx`
- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/utils/dataExplorerPaths.ts`
- `web_app/src/utils/storyScreenOmit.test.ts`
- `web_app/src/utils/storyScreenOmit.ts`
- `web_app/src/utils/topicStoryScreens.test.ts`
- `web_app/src/utils/topicStoryScreens.ts`
- `web_docs/docs/development/topic-story-screens.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `e5dfb7e3e02a`.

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
