---
pr: 4994
branch: feat/4991-news-author-bylines
title: "feat(news): extract and serve journalist author bylines from archive.org pages (#4991)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator (Antigravity)
verdict: approve
---

# PR Review: feat(news): extract and serve journalist author bylines from archive.org pages (#4991)

## Summary

Extracts journalist bylines (`"authors": [{"name": ...}]`, `"author": {"name": ...}`, `"author": "..."`) from embedded page JSON in `local_news.py`, paired strictly within each story's own stretch between URLs (never guessing across stories). Passes `author` through `bronze_news_item.raw`, `stg_news_item`, `place_local_news` (contract-enforced nullable `text`), and `GET /api/news` (`NewsItem.author`), where `PlaceNewsList` already displays `· By <author>`.

## Scope of Change

- `api/routes/news.py`
- `dbt_project/models/staging/stg_news_item.sql`
- `dbt_project/models/staging/_schema_stg_news_item.yml`
- `dbt_project/models/marts/place_local_news.sql`
- `dbt_project/models/marts/_schema_place_local_news.yml`
- `packages/ingestion/src/ingestion/internet_archive/local_news.py`
- `packages/ingestion/tests/test_internet_archive_local_news_4896.py`

## Verification

- `ruff format` & `ruff check`: clean.
- `pytest` (`local_news` + news API tests): 123 passed.
- Local dev `dbt build --select stg_news_item place_local_news`: `PASS=28 WARN=0 ERROR=0`.

## Scans

- **Secrets:** none.
- **Fabricated data:** none (never guesses an author across stories).
- **Personal data:** public journalist bylines only; headlines remain subject to `news_gate`.
- **Destructive data changes:** none (nullable column added).

## Findings

### 🔴 Blocking

None.

### 🟡 Nits

None.
