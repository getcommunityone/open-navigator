---
pr: 2017
branch: feat/2016-map-v4-positions
title: "feat(topics): color the topic maps from the v4 position readings, with one shared key and a Public / Council / All choice (#2016)"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: 0fbf594c171ce9cefc3e15c38f5a21791e79439b
verdict: approve
---

# PR Review: feat(topics): color the topic maps from the v4 position readings, with one shared key and a Public / Council / All choice (#2016)

## Summary

Automated review (#648) for PR #2017 on `feat/2016-map-v4-positions`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topics.py`
- `api/topic_readings.py`
- `tests/test_api_meeting_headline.py`
- `tests/test_api_topic_places.py`
- `tests/test_api_topic_readings.py`
- `tests/test_api_topic_said.py`
- `tests/test_api_topic_state_map.py`
- `tests/test_api_topics.py`
- `web_app/src/api/topics.ts`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/readingKey.test.ts`
- `web_app/src/components/home/readingKey.ts`
- `web_app/src/components/home/storyColors.ts`
- `web_app/src/components/stance/ReadingScope.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/TopicCountyMap.test.tsx`
- `web_app/src/components/stance/TopicCountyMap.tsx`
- `web_app/src/components/stance/TopicPositionsBreakdown.tsx`
- `web_app/src/pages/TopicStory.test.tsx`
- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/utils/heroPrefetch.ts`
- `web_app/src/utils/storyCaption.ts`
- `web_app/src/utils/storyCaptionPosition.test.ts`
- `web_app/src/utils/topicStance.ts`
- `web_docs/docs/development/jev-topic-positions-design.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `0fbf594c171c`.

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
