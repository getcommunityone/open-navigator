---
pr: 1946
branch: feat/1941-news-in-search
title: "feat(search): news stories are a search result type, with the matched words shown"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 41fc546dee726e8faa36ff67bb96db31b150d252
verdict: approve
---

# PR Review: feat(search): news stories are a search result type, with the matched words shown

## Summary

Automated review (#648) for PR #1946 on `feat/1941-news-in-search`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/search.py`
- `api/routes/search_postgres.py`
- `tests/test_api_search_news.py`
- `web_app/src/components/StoryLenses.tsx`
- `web_app/src/lib/newsSearch.test.ts`
- `web_app/src/lib/newsSearch.ts`
- `web_app/src/lib/searchCategories.test.ts`
- `web_app/src/lib/searchCategories.ts`
- `web_app/src/pages/UnifiedSearch.tsx`
- `web_docs/docs/guides/unified-search.md`

## CI Status

See the PR checks on `41fc546dee72`.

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
