---
pr: 3729
branch: feat/1683-news-sitemaps
title: "feat(ingestion): read news sitemaps for the seed's outlets and add the news_outlet seed"
author: claude (cloud worker 7)
reviewed_at: 2026-12-15
reviewer: python-packages-specialist (read-only subagent), verified by the coordinator
head_sha: 54e24ba
verdict: approve-with-nits
---

# PR Review: feat(ingestion): read news sitemaps for the seed's outlets and add the news_outlet seed

## Summary

Closes #1683. Adds `ingestion.news.sitemaps` (robots.txt `Sitemap:` lines, one level of index, Google News entries,
GDELT keep rule, `bronze.bronze_news_item` upsert), `PoliteFetcher.sitemaps()`, the `news_outlet` seed, and
`outlet_key`/`feed_kind` on `local_news_feeds`. The reviewer read the diff against the rubric, AGENTS.md and the
issue; each finding below was checked against the code by the coordinator.

## Scope of Change

- New: `packages/ingestion/src/ingestion/news/sitemaps.py`, `dbt_project/seeds/news_outlet.csv`, two XML fixtures,
  `packages/ingestion/tests/test_news_sitemaps.py`.
- Changed: `community_events.py` (`PoliteFetcher.sitemaps`), `news_feeds.py` (two columns; `usable` needs `rss`),
  `local_news_feeds.csv`, `dbt_project/seeds/schema.yml`, `news-podcast-linking-design.md`.

## CI Status

Locally: 13 sitemap tests and the existing news/feed tests pass (88 before the size-cap fix); ruff clean on new files.
`dbt parse`/`dbt seed` not run: dbt Hub is unreachable from this cloud session. Required checks are read on the head
commit before merge.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: none.
- Fabricated data: none. Unchecked seed columns are blank; the fixture headlines are example text in tests only.
- Personal data: none; only an outlet's headline, URL and date are read.
- Scraping: through `PoliteFetcher` (`open-navigator` UA, robots.txt and Crawl-delay per sitemap URL and redirect,
  3 s per host); 403/429 stops the host for the run with no retry. No crawl was run from here.
- Destructive data changes: none (upserts only).

## Findings

### 🔴 Blocking
None.

### 🟡 Should fix
None. (Fixed in this PR: a sitemap body is capped at 50 MB, the protocol limit, before inflating and parsing.)

## Nits
- A 403/429 from a sitemap on another host (a CDN) ends that outlet's remaining sitemaps too; errs on the polite side.
- `stopped` is keyed on the requested host, so a redirect to another host that answers 429 marks the original host.
- An outlet is read when any of its feeds is enabled; no row is `news_sitemap` yet, so the loader does not filter on
  `feed_kind`. Revisit if sitemap rows are added per outlet.
