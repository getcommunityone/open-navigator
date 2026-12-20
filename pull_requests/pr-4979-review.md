---
pr: 4979
branch: feat/4976-curated-outlet-places
title: "feat(news): match curated news outlets to Atlanta, Seattle, and Tuscaloosa (#4976)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator (Antigravity)
verdict: approve-with-nits
---

# PR Review: feat(news): match curated news outlets to Atlanta, Seattle, and Tuscaloosa (#4976)

## Summary

Adds a `news_outlet_seed` rule (`rule_rank = 0`) to `int_ia_local_news_site__place` so curated non-competitor outlets in `dbt_project/seeds/news_outlet.csv` match their home city even when their homepage title omits `"City, ST"`. Fills `home_jurisdiction_id` for `ajc.com` and `roughdraftatlanta.com` (`atlanta_1304000`), `seattletimes.com` (`seattle_5363000`), and `tuscaloosathread.com` / `wvua23.com` (`tuscaloosa_0177256`). Adds `select_sites()` to `local_news.py` so `--sites` can query non-competitor domains outside the `local-news-us` seed list on Wayback.

## Scope of Change

- `dbt_project/seeds/news_outlet.csv`
- `dbt_project/models/intermediate/int_ia_local_news_site__place.sql`
- `dbt_project/models/intermediate/_schema_int_ia_local_news_site__place.yml`
- `packages/ingestion/src/ingestion/internet_archive/local_news.py`
- `packages/ingestion/tests/test_internet_archive_local_news_4896.py`
- `web_docs/docs/data-sources/internet-archive-local-news.md`

## Verification

- `ruff format` & `ruff check`: clean.
- `pytest packages/ingestion/tests/test_internet_archive_local_news_4896.py`: 23 passed.
- Local dev `dbt build --select news_outlet int_ia_local_news_site__place news_item_jurisdiction place_local_news`: `PASS=48 WARN=0 ERROR=1` (1 pre-existing unrelated `relationships_local_news_feeds_outlet_key__outlet_key__ref_news_outlet_` error on `local_news_feeds`).
- Local dev `public.place_local_news`: 18 non-competitor `archive.org` stories (0 Patch): Atlanta 12 (`ajc.com` 6, `roughdraftatlanta.com` 6), Baltimore 4 (`baltimoresun.com` 4), Seattle 2 (`seattletimes.com` 2).

## Scans

- **Secrets:** none.
- **Fabricated data:** none.
- **Personal data:** none.
- **Destructive data changes:** none.
- **Docs with the change:** `web_docs/docs/data-sources/internet-archive-local-news.md` updated.

## Findings

### 🔴 Blocking

None.

### 🟡 Nits

- Pre-existing schema test `relationships_local_news_feeds_outlet_key__outlet_key__ref_news_outlet_` references missing column `outlet_key` on `local_news_feeds`; unrelated to this PR.
