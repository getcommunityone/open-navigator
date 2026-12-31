---
pr: 5799
branch: feat/5796-place-news-picks
title: "feat(news): a town's own paper and a news video added by hand show on its page (#5796)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: be153e25bae517df58bc9d574693b1a510a68e4f
verdict: approve
---

# PR Review: feat(news): a town's own paper and a news video added by hand show on its page (#5796)

## Summary

Automated review (#648) for PR #5799 on `feat/5796-place-news-picks`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.github/workflows/ia-local-news-wayback.yml`
- `api/routes/news.py`
- `dbt_project/contracts/place_local_news.odcs.yaml`
- `dbt_project/macros/news_gate.sql`
- `dbt_project/models/marts/_schema_place_local_news.yml`
- `dbt_project/models/marts/place_local_news.sql`
- `dbt_project/models/staging/_schema_stg_news_item.yml`
- `dbt_project/models/staging/stg_news_item__place_pick.sql`
- `dbt_project/seeds/local_news_feeds.csv`
- `dbt_project/seeds/news_outlet.csv`
- `packages/core-lib/src/core_lib/privacy/news_gate.py`
- `packages/hosting/src/hosting/news_nightly.py`
- `packages/hosting/tests/test_news_nightly_5673.py`
- `packages/ingestion/src/ingestion/news/add_place_story.py`
- `packages/ingestion/tests/test_add_place_story_5796.py`
- `tests/db/test_local_news_nightly_5673.py`
- `tests/test_api_news.py`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/data-sources/local-news-nightly.md`
- `web_docs/docs/development/news-podcast-linking-design.md`

## CI Status

See the PR checks on `be153e25bae5`.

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
