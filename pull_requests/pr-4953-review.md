---
pr: 4953
branch: fix/4943-wayback-pace
title: "fix(ingestion): pace the Wayback local news read under the Wayback Machine's limit (#4943)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator (Antigravity)
verdict: approve
---

# PR Review: fix(ingestion): pace the Wayback local news read under the Wayback Machine's limit (#4943)

## Summary

Slows the Internet Archive local news Wayback reader to stay under the Wayback Machine's CDX API rate limit:
- `DELAY = 2.5` (24 req/min max), single shard at a time (`max-parallel: 1`).
- `CONNECT_FAILS = 3`, `COOLDOWN = 600.0`: waits 10 minutes once after three consecutive `ConnectError`/`ConnectTimeout` responses, resets on success, and raises `Blocked` (exit 3) on a second run of three.
- Splits the manual full run into 16 shards (~386 sites each) so every shard fits inside the 350-minute job limit.
- Adds unit tests for the cooldown/stop behavior and default pace, and updates `web_docs/docs/data-sources/internet-archive-local-news.md`.

## Scope of Change

- `.github/workflows/ia-local-news-wayback.yml`
- `packages/ingestion/src/ingestion/internet_archive/local_news.py`
- `packages/ingestion/tests/test_internet_archive_local_news_4896.py`
- `web_docs/docs/data-sources/internet-archive-local-news.md`

## Verification

- `ruff format` and `ruff check` on the modified Python files: clean.
- `pytest packages/ingestion/tests/test_internet_archive_local_news_4896.py`: 22 passed.

## Scans

- **Secrets:** none.
- **Fabricated data:** none.
- **Personal data:** none; no changes to stored fields or serving.
- **Destructive data changes:** none.
- **Scraping rules (AGENTS.md):** strictly more polite than before (one request at a time across the whole run, ≥2.5 s apart, cooldown and stop on repeated refused/timed-out connections).
- **Docs with the change:** `web_docs/docs/data-sources/internet-archive-local-news.md` updated in the same PR.

## Findings

### 🔴 Blocking

None.

### 🟡 Nits

None.
