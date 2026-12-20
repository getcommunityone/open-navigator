---
pr: 4899
branch: feat/4896-ia-local-news
title: "feat(news): local news for every place from archive.org's Local News – U.S. collection (#4896)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator (Claude Code, /create-pr flow)
verdict: approve-with-nits
---

# PR Review: feat(news): local news for every place from archive.org's Local News – U.S. collection (#4896)

## Summary

Adds `python -m ingestion.internet_archive.local_news`, which:
- loads the Internet Archive's Local News – U.S. seed list (6,171 sites) into bronze;
- reads each site's saved homepages from the Wayback Machine in a manual GitHub Actions job;
- lands the stories in `bronze_news_item` with `source = 'ia_local_news'`.

dbt matches each site to one city or town (`int_ia_local_news_site__place`: Patch path, JSON-LD address, "City, ST" in
the title). `news_item_jurisdiction` gains `match_basis = 'outlet_home'`.

The workflow ran three times on this PR against 6 real sites. The last run read 392 stories with the sites' own
headlines (Seattle Times 71, AJC 122, Rough Draft Atlanta 103, Patch Tuscaloosa 25) at 24–54 s a site. Locally,
428 of the 523 Patch town pages and the Tuscaloosa News match a place. Approve with nits.

## Scope of Change

- Files changed: 13 (+1,615 / -7)
- Areas: packages/ingestion, .github/workflows, dbt_project (staging, intermediate, marts), web_docs

## CI Status

The Wayback smoke run (`Internet Archive local news`, PR trigger) passed on f64ea1eb2. Required checks are on the PR.

## Scans

- **Secrets:** none. The workflow uses no secrets, and the diff adds no keys or tokens.
- **Fabricated data:** none. Every headline is the site's own link text, or the `headline` field next to the story's
  URL in the site's page data. A story is never given a headline guessed across stories: the page's own order decides
  the pairing, and a test covers it.
- **Personal data:** headlines are kept in bronze and gold only; nothing new is served. Obituary paths are skipped.
  A headline can name a private person or a student, so the serving step must apply the privacy rules before showing
  headlines. That is a requirement on the follow-up PR, not a defect here.
- **Destructive data changes:** none. `CREATE TABLE IF NOT EXISTS` and upserts only. No dbt model is removed, and
  `news_item_jurisdiction` keeps its 8,537 gdelt_place rows.

## Rules

- **Scraping (AGENTS.md):**
  - Requests go to the Internet Archive's public Wayback Machine and CDX API, never to the news sites.
  - Each request names `open-navigator`. Each shard makes one request at a time, at least 1 s apart, and at most two
    shards run at once.
  - A 403, or a second or untimed 429, stops a shard and keeps what it read. A 5xx is retried once.
- **Big jobs:** the sum is on the docs page and in the workflow header. 6,171 sites at 24–54 s, two shards at once,
  is about 30 hours. It is free, Patch town pages go first, and each shard's artifact can be loaded as soon as it
  finishes.
- **Docs with the change:** the new page `web_docs/docs/data-sources/internet-archive-local-news.md` and an entry in
  `citations.md`.
- **Issue:** #4896 has the four parts. A dated line records the `site_key` grain and the homepage method.

## Findings

### 🔴 Blocking

None.

### 🟡 Nits

- Section links whose address has four or more words ("Letters to the Editor") still pass the story rule. They're
  harmless in gold, but the serving step should filter to local government news.
- `tuscaloosanews.com` (Gannett) gives no stories from its saved homepages. That site also refuses our direct
  request ("Access Restricted"). This is listed as a limit on the docs page.
- A timeout on one site (Patch Atlanta in the third run) leaves it empty for that run. A later run can name failed
  sites with `--sites`.

## Not in this PR

- Showing these stories on each place's news page (with privacy and local-government filters) is the next PR.
