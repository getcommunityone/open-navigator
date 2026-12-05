---
pr: 1858
branch: feat/1851-topic-status-web
title: "feat(web): redirect merged topics, retire pages, hide inactive themes (#1851)"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 760f3a5f7f0e7d45597aea074efe9daa256f670d
verdict: approve
---

# PR Review: feat(web): redirect merged topics, retire pages, hide inactive themes (#1851)

## Summary

Automated review (#648) for PR #1858 on `feat/1851-topic-status-web`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topics.py`
- `api/topic_registry.py`
- `pull_requests/pr-1855-review.md`
- `tests/test_topic_registry.py`
- `web_app/src/api/topics.ts`
- `web_app/src/hooks/useHotTopics.ts`
- `web_app/src/hooks/useInactiveTopics.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/BrowseAllTopics.tsx`
- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/pages/TopicStoryStatus.test.tsx`

## CI Status

See the PR checks on `760f3a5f7f0e`.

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
