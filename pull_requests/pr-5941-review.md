---
pr: 5941
branch: feat/5937-county-news-on-town-pages
title: "feat(news): a town's news includes its county's stories, marked with the county's name (#5937)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 59f7de93cc778703c03150f271ed947ec5874106
verdict: approve
---

# PR Review: feat(news): a town's news includes its county's stories, marked with the county's name (#5937)

## Summary

Automated review (#648) for PR #5941 on `feat/5937-county-news-on-town-pages`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/news.py`
- `tests/db/test_news_topics_local_stories_5690.py`
- `tests/test_api_news.py`
- `web_app/src/api/news.ts`
- `web_app/src/components/place/PlaceNewsList.test.tsx`
- `web_app/src/components/place/PlaceNewsList.tsx`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/data-sources/local-news-nightly.md`

## CI Status

See the PR checks on `59f7de93cc77`.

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
