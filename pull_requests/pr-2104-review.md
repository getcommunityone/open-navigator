---
pr: 2104
branch: feat/2100-topic-active-flag
title: "feat(topics): an active flag on topics, with five active for the first release"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: 9f8556556065b895feeb4a17a0bcfcb3fbfb0068
verdict: approve
---

# PR Review: feat(topics): an active flag on topics, with five active for the first release

## Summary

Automated review (#648) for PR #2104 on `feat/2100-topic-active-flag`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topics.py`
- `api/seo.py`
- `api/topic_registry.py`
- `dbt_project/seeds/schema.yml`
- `dbt_project/seeds/topic_activation.csv`
- `pull_requests/pr-2104-review.md`
- `tests/test_api_topic_places.py`
- `tests/test_api_topic_yoy.py`
- `tests/test_topic_registry.py`
- `web_app/src/api/topics.ts`
- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/utils/topicStories.test.ts`
- `web_app/src/utils/topicStories.ts`
- `web_docs/docs/development/topic-activation.md`

## CI Status

See the PR checks on `9f8556556065`.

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
