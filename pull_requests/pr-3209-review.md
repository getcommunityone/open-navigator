---
pr: 3209
branch: feat/3199-news-paste-admin
title: "feat(admin): news refresh screen saves pasted Google News results into news_story (#3199)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 8271387bbc653cc21b44ccbfab41feac433b77cd
verdict: approve
---

# PR Review: feat(admin): news refresh screen saves pasted Google News results into news_story (#3199)

## Summary

Automated review (#648) for PR #3209 on `feat/3199-news-paste-admin`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/routes/news.py`
- `api/routes/news_paste.py`
- `api/routes/search_postgres.py`
- `dbt_project/contracts/news_story.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/dbt_project.yml`
- `dbt_project/macros/ensure_news_paste_tables.sql`
- `dbt_project/models/marts/_schema_news_story.yml`
- `dbt_project/models/marts/news_story.sql`
- `dbt_project/models/staging/_schema_stg_news_paste_story.yml`
- `dbt_project/models/staging/_sources_news_paste.yml`
- `dbt_project/models/staging/stg_news_paste_story.sql`
- `packages/ingestion/src/ingestion/news/paste.py`
- `packages/ingestion/src/ingestion/news/paste_store.py`
- `packages/ingestion/tests/fixtures/news/google_news_paste_data_centers_al_2026_12_11.txt`
- `packages/ingestion/tests/test_news_paste.py`
- `tests/test_api_news.py`
- `tests/test_api_news_paste.py`
- `web_app/src/App.tsx`
- `web_app/src/api/news.ts`
- `web_app/src/api/newsPaste.ts`
- `web_app/src/components/AdminLayout.tsx`
- `web_app/src/components/home/HomeOutcomesScroller.test.tsx`
- `web_app/src/components/stance/NewsBlock.test.tsx`
- `web_app/src/components/stance/NewsBlock.tsx`
- `web_app/src/components/stance/storyCharts.css`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/NewsRefreshAdminPage.tsx`
- `web_app/src/utils/adminPaths.ts`
- `web_app/src/utils/docsLinks.ts`
- `web_app/src/utils/homeSignals.ts`
- `web_app/src/utils/newsPaste.test.ts`
- `web_app/src/utils/newsPaste.ts`
- `web_docs/docs/development/news-paste-refresh.md`
- `web_docs/sidebars.ts`

## CI Status

See the PR checks on `8271387bbc65`.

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
