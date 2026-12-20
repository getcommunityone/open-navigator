---
pr: 4899
branch: feat/4896-ia-local-news
title: "feat(news): local news for every place from archive.org's Local News \u2013 U.S. collection (#4896)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: github-actions
head_sha: 4da7561ccaf725cf6602cd33bcb9bcb32c355a02
verdict: approve
---

# PR Review: feat(news): local news for every place from archive.org's Local News – U.S. collection (#4896)

## Summary

Automated review (#648) for PR #4899 on `feat/4896-ia-local-news`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.github/workflows/ia-local-news-wayback.yml`
- `dbt_project/models/intermediate/_schema_int_ia_local_news_site__place.yml`
- `dbt_project/models/intermediate/int_ia_local_news_site__place.sql`
- `dbt_project/models/marts/_schema_news_item.yml`
- `dbt_project/models/marts/news_item_jurisdiction.sql`
- `dbt_project/models/staging/_schema_stg_ia_local_news__site.yml`
- `dbt_project/models/staging/_sources_ia_local_news.yml`
- `dbt_project/models/staging/stg_ia_local_news__site.sql`
- `packages/ingestion/src/ingestion/internet_archive/local_news.py`
- `packages/ingestion/tests/test_internet_archive_local_news_4896.py`
- `pull_requests/pr-4899-review.md`
- `web_docs/docs/data-sources/citations.md`
- `web_docs/docs/data-sources/internet-archive-local-news.md`

## CI Status

See the PR checks on `4da7561ccaf7`.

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
