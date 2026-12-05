---
pr: 1838
branch: feat/1834-news-block
title: "feat(news): an \"In the news\" block on the story pages, served only through a name gate"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 1df5365626dba5f2d79fbc080a0f0680d306ac5a
verdict: approve
---

# PR Review: feat(news): an "In the news" block on the story pages, served only through a name gate

## Summary

Automated review (#648) for PR #1838 on `feat/1834-news-block`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/routes/news.py`
- `dbt_project/contracts/news_story.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_news_story.yml`
- `dbt_project/models/marts/news_story.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `tests/test_api_news.py`
- `web_app/src/api/news.ts`
- `web_app/src/components/stance/NewsBlock.test.tsx`
- `web_app/src/components/stance/NewsBlock.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/components/stance/storyCharts.css`
- `web_app/src/hooks/useNews.ts`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/pages/TopicStory.tsx`
- `web_docs/docs/development/data-contracts.md`
- `web_docs/docs/development/news-podcast-linking-design.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `1df5365626db`.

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
