---
pr: 2106
branch: feat/2101-most-contested-default
title: "feat(topics): maps open on the most contested question for the scope viewed"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: 8eaaa4d9453ab84b25919e4847049f962d0d72c6
verdict: approve
---

# PR Review: feat(topics): maps open on the most contested question for the scope viewed

## Summary

Automated review (#648) for PR #2106 on `feat/2101-most-contested-default`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_caption_facts.py`
- `api/routes/topic_policy.py`
- `api/routes/topics.py`
- `api/topic_readings.py`
- `pull_requests/pr-2106-review.md`
- `tests/test_api_topic_readings.py`
- `tests/test_api_topics.py`
- `web_app/src/api/topics.ts`
- `web_app/src/hooks/useTopicReading.tsx`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/pages/TopicStory.tsx`
- `web_docs/docs/development/jev-topic-positions-design.md`

## CI Status

See the PR checks on `8eaaa4d9453a`.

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
