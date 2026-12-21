---
pr: 5014
branch: fix/4986-skip-per-site-cdx-403
title: "fix(ingestion): skip isolated per-site CDX 403s and stop only on 3 in a row (#4986)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: antigravity
verdict: approve
---

# PR Review: fix(ingestion): skip isolated per-site CDX 403s and stop only on 3 in a row (#4986)

## Summary

Adds `FORBIDDEN_FAILS = 3` in `packages/ingestion/src/ingestion/internet_archive/local_news.py` so isolated per-site Wayback CDX `403` responses (e.g. robots-excluded domains like `app.com` and `clarionledger.com`) are logged and skipped instead of aborting the whole run. Three consecutive `403`s, a second/untimed/long `429`, or a second run of `CONNECT_FAILS` refused connections still raise `Blocked` (exit 3). Any non-403 response resets the counter.

## Scope of Change

- `packages/ingestion/src/ingestion/internet_archive/local_news.py`
- `packages/ingestion/tests/test_internet_archive_local_news_4896.py`

## Verification

- `pytest -q packages/ingestion/tests/test_internet_archive_local_news_4896.py`: 24 passed.
- `ruff check`: clean on both files.
- Verified live against `app.com` (403, skipped as `1 of 3 in a row`) and continued into remaining sites.

## Scans

- **Secrets:** none.
- **Fabricated data:** none.
- **Personal data:** none.
- **Destructive data changes:** none.
- **Nonprofit neutrality:** unaffected.

## Findings

### Blocking
- None.

### Important
- None.

### Nits
- None.
