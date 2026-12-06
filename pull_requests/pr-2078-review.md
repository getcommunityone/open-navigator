---
pr: 2078
branch: feat/2042-dc-story-compare
title: "feat(stories): the Data Center Story's maps get the Compare menu and v4 readings, with neutral off by default"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: 9a9b5df3bc50bafdb58b45746007aa05b87a45da
verdict: approve
---

# PR Review: feat(stories): the Data Center Story's maps get the Compare menu and v4 readings, with neutral off by default

## Summary

Automated review (#648) for PR #2078 on `feat/2042-dc-story-compare`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/national-map-colors.check.mjs`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/readingKey.test.ts`
- `web_app/src/components/home/readingKey.ts`
- `web_app/src/components/stance/CompareMenu.test.tsx`
- `web_app/src/components/stance/CompareMenu.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/hooks/useTopicReading.tsx`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/utils/dataStory.ts`
- `web_app/src/utils/topicStance.ts`
- `web_app/src/utils/topicStateQuotes.test.ts`
- `web_app/src/utils/topicStateQuotes.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `9a9b5df3bc50`.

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
