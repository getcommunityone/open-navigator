---
pr: 4436
branch: fix/4419-neutral-story-titles
title: "fix(stories): headlines speak for the meetings we have read, never for a place (#4419)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 1c5047e7bcddfddae2c43c52a833cd79da0a0da5
verdict: approve
---

# PR Review: fix(stories): headlines speak for the meetings we have read, never for a place (#4419)

## Summary

Automated review (#648) for PR #4436 on `fix/4419-neutral-story-titles`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/pr-4436-review.md`
- `web_app/src/components/home/HomeCandidateTopicCard.tsx`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/TopicSelect.test.tsx`
- `web_app/src/components/home/topicMapProps.test.tsx`
- `web_app/src/components/home/topicMapProps.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/components/stance/crashLayer.test.tsx`
- `web_app/src/components/stance/stationsLayer.test.tsx`
- `web_app/src/components/stance/venueLayer.test.tsx`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/utils/dataStory.ts`
- `web_app/src/utils/heroPoints.test.ts`
- `web_app/src/utils/heroPoints.ts`
- `web_app/src/utils/stanceEvidence.ts`
- `web_app/src/utils/stanceHeadline.test.ts`
- `web_app/src/utils/storyCaption.test.ts`
- `web_app/src/utils/storyCaption.ts`
- `web_app/src/utils/storyCaptionAllQuestions.test.ts`
- `web_app/src/utils/storyCaptionDivided.test.ts`
- `web_app/src/utils/storyCaptionLeanGate.test.ts`
- `web_app/src/utils/storyCaptionPosition.test.ts`
- `web_app/src/utils/storyCaptionStateScope.test.ts`
- `web_app/src/utils/storyCaptionStrong.test.ts`
- `web_app/src/utils/storyStrongVerbGuard.test.ts`
- `web_app/src/utils/topicPositions.ts`
- `web_docs/docs/development/site-usability-refactor-design.md`
- `web_docs/docs/development/story-captions.md`
- `web_docs/docs/development/story-statements-where-you-sit.md`

## CI Status

See the PR checks on `1c5047e7bcdd`.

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
