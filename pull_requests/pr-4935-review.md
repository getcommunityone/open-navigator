---
pr: 4935
branch: feat/4916-place-local-news
title: "feat(news): show each place's local news-site stories on its Local News tab (#4916)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: github-actions
head_sha: 534a3fa0178d7d8ad4356f20fe37f453e2296846
verdict: approve
---

# PR Review: feat(news): show each place's local news-site stories on its Local News tab (#4916)

## Summary

Automated review (#648) for PR #4935 on `feat/4916-place-local-news`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/news.py`
- `dbt_project/contracts/place_local_news.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_place_local_news.yml`
- `dbt_project/models/marts/place_local_news.sql`
- `dbt_project/models/staging/_schema_stg_news_item.yml`
- `dbt_project/models/staging/stg_news_item.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `tests/test_api_news.py`
- `web_app/src/api/news.ts`
- `web_app/src/components/place/PlaceNewsList.test.tsx`
- `web_app/src/components/place/PlaceNewsList.tsx`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/data-sources/internet-archive-local-news.md`

## CI Status

See the PR checks on `534a3fa0178d`.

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
