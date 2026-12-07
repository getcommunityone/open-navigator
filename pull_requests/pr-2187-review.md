---
pr: 2187
branch: feat/2182-where-its-moving
title: "feat(topics): a 'Where it's moving' story screen ranking places active on a topic"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 666871c637048f9c3093961b2653738eb6d8479d
verdict: approve
---

# PR Review: feat(topics): a 'Where it's moving' story screen ranking places active on a topic

## Summary

Automated review (#648) for PR #2187 on `feat/2182-where-its-moving`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/routes/topic_moving.py`
- `tests/test_api_topic_moving.py`
- `web_app/src/api/topicMoving.ts`
- `web_app/src/components/stance/MovingPanel.css`
- `web_app/src/components/stance/MovingPanel.tsx`
- `web_app/src/hooks/useTopicMoving.ts`
- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/utils/topicMoving.test.ts`
- `web_app/src/utils/topicMoving.ts`
- `web_app/src/utils/topicStoryScreens.test.ts`
- `web_app/src/utils/topicStoryScreens.ts`
- `web_docs/docs/development/where-its-moving.md`

## CI Status

See the PR checks on `666871c63704`.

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
