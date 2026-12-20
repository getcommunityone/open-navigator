---
pr: 4963
branch: fix/4962-exclude-patch-competitors
title: "fix(news): add Patch to proprietary competitors and exclude competitors from local news (#4962)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator (Antigravity)
verdict: approve
---

# PR Review: fix(news): add Patch to proprietary competitors and exclude competitors from local news (#4962)

## Summary

Adds Patch (`patch.com`) to the Proprietary competitors list and `BLOCKED_HOSTS`, and excludes proprietary competitors (except `openpublica.com`) from the Internet Archive local news pipeline (`local_news.py`, `int_ia_local_news_site__place.sql`, `place_local_news.sql`, `.github/workflows/ia-local-news-wayback.yml`). Keeps `archive.org` as the primary source. Updates both Python and dbt unit tests and docs.

## Scope of Change

- `.github/workflows/ia-local-news-wayback.yml`
- `CITATIONS.md`
- `dbt_project/models/intermediate/int_ia_local_news_site__place.sql`
- `dbt_project/models/marts/_schema_place_local_news.yml`
- `dbt_project/models/marts/place_local_news.sql`
- `packages/ingestion/src/ingestion/data_centers/community_events.py`
- `packages/ingestion/src/ingestion/internet_archive/local_news.py`
- `packages/ingestion/tests/test_internet_archive_local_news_4896.py`
- `web_docs/docs/data-sources/citations.md`
- `web_docs/docs/data-sources/internet-archive-local-news.md`

## Verification

- `ruff check` on `local_news.py` and its test file: clean.
- `pytest packages/ingestion/tests/test_internet_archive_local_news_4896.py`: 22 passed.
- `dbt build --select int_ia_local_news_site__place place_local_news`: `PASS=30 WARN=0 ERROR=0`.
- Confirmed 0 `patch.com` rows in `public.place_local_news` and `intermediate.int_ia_local_news_site__place`.

## Scans

- **Secrets:** none.
- **Fabricated data:** none.
- **Personal data:** none.
- **Destructive data changes:** none (bronze data preserved; exclusion filters in loader and dbt).
- **Docs with the change:** `citations.md`, `CITATIONS.md`, and `internet-archive-local-news.md` updated.

## Findings

### 🔴 Blocking

None.

### 🟡 Nits

None.
