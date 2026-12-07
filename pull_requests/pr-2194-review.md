---
pr: 2194
branch: feat/2189-conference-map
title: "feat(conferences): a Conferences screen with a pin map and list on topic stories"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: b8d753e1bee89a7a36684dc3da8934ac7431e603
verdict: approve
---

# PR Review: feat(conferences): a Conferences screen with a pin map and list on topic stories

## Summary

Automated review (#648) for PR #2194 on `feat/2189-conference-map`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/routes/topic_conferences.py`
- `tests/test_api_topic_conferences.py`
- `web_app/src/api/topicConferences.ts`
- `web_app/src/components/stance/ConferencesPanel.css`
- `web_app/src/components/stance/ConferencesPanel.tsx`
- `web_app/src/hooks/useTopicConferences.ts`
- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/utils/topicConferences.test.ts`
- `web_app/src/utils/topicConferences.ts`
- `web_app/src/utils/topicStoryScreens.test.ts`
- `web_app/src/utils/topicStoryScreens.ts`
- `web_docs/docs/development/conference-map.md`

## CI Status

See the PR checks on `b8d753e1bee8`.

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
