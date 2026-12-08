---
pr: 2619
branch: feat/2592-all-questions
title: "feat(topics): All questions as the default topic map reading, with the meeting count in the title"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: 86d0881e9fe55cb96d493ea835ba8ae32bb53445
verdict: approve
---

# PR Review: feat(topics): All questions as the default topic map reading, with the meeting count in the title

## Summary

Automated review (#648) for PR #2619 on `feat/2592-all-questions`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_caption_facts.py`
- `api/routes/topics.py`
- `api/topic_readings.py`
- `pull_requests/assets/2619/al-all-questions.png`
- `pull_requests/assets/2619/al-one-question.png`
- `pull_requests/assets/2619/national-hover-texas.png`
- `pull_requests/pr-2619-review.md`
- `tests/test_api_topic_caption_facts.py`
- `tests/test_api_topic_policy.py`
- `tests/test_api_topic_readings.py`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/MeetingCountTitle.test.tsx`
- `web_app/src/components/home/MeetingCountTitle.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/calloutQuestion.test.ts`
- `web_app/src/components/home/calloutQuestion.ts`
- `web_app/src/components/home/readingKey.test.ts`
- `web_app/src/components/home/readingKey.ts`
- `web_app/src/components/stance/QuestionMenu.test.tsx`
- `web_app/src/components/stance/QuestionMenu.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/TopicCountyMap.tsx`
- `web_app/src/hooks/askedProposition.test.ts`
- `web_app/src/hooks/useTopicReading.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/utils/allQuestionsWords.ts`
- `web_app/src/utils/propositionColor.ts`
- `web_docs/docs/development/jev-topic-positions-design.md`
- `web_docs/docs/development/map-colour-rule.md`

## CI Status

See the PR checks on `86d0881e9fe5`.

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
