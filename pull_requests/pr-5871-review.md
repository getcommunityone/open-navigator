---
pr: 5871
branch: fix/5690-news-topics-local-stories
title: "fix(news): local stories keep to the topics a news tab asks for"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 0d6cc85cc3cfe2ea898cd2277b6f277c802520a5
verdict: approve
---

# PR Review: fix(news): local stories keep to the topics a news tab asks for

## Summary

Automated review (#648) for PR #5871 on `fix/5690-news-topics-local-stories`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/news.py`
- `tests/db/test_news_topics_local_stories_5690.py`
- `tests/test_api_news.py`
- `web_docs/docs/data-sources/internet-archive-local-news.md`

## CI Status

See the PR checks on `0d6cc85cc3cf`.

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
