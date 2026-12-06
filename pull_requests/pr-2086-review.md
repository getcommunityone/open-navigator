---
pr: 2086
branch: feat/2080-question-picker
title: "feat(stories): a Question picker on the topic maps, with the key and caption naming the question"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: 95b0fc1651d2dea3d193e2bef8cadec9845a8444
verdict: approve
---

# PR Review: feat(stories): a Question picker on the topic maps, with the key and caption naming the question

## Summary

Automated review (#648) for PR #2086 on `feat/2080-question-picker`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/pr-2086-review.md`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/readingKey.test.ts`
- `web_app/src/components/home/readingKey.ts`
- `web_app/src/components/stance/QuestionMenu.test.tsx`
- `web_app/src/components/stance/QuestionMenu.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/components/stance/TopicCountyMap.tsx`
- `web_app/src/hooks/useTopicReading.tsx`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/utils/storyCaption.ts`
- `web_app/src/utils/storyCaptionStrong.test.ts`
- `web_app/src/utils/topicPositions.ts`
- `web_docs/docs/development/jev-topic-positions-design.md`

## CI Status

See the PR checks on `95b0fc1651d2`.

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
