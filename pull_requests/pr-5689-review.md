---
pr: 5689
branch: feat/5673-nightly-local-news
title: "feat(ingestion): read local news every night from the papers' own feeds"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: 760134587aa6570a8d0f8e68a810f585f097c154
verdict: approve-with-nits
---

# PR Review: local news every night

## Summary

A timer reads 36 papers' own feeds and the Internet Archive's nightly copy, rebuilds the town pages' news, and tells the daily
brief. A free word rule stands in for the paid screen. The code was written by a helper agent and read here line by line.

## Scope of Change

38 files: the feed loader, the nightly job and its timer, the word rule and two tables in dbt, one new field on `GET /api/news`,
"News last checked" on the town page, the daily brief's line, the nightly GitHub read, docs and tests.

## CI Status

Pending when this was written. Merge only when every required check is green on the newest commit.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

1. **The Public Safety tab gets every local news story, as on `main` today** (`api/routes/news.py`, the `topics` filter isn't applied
   to local stories). This change adds more of them. Filed as its own issue.
2. **A newly matched site must be added by hand** to `NIGHTLY_SITES` in the workflow. The docs say so.

### 🔵 Nits

- The rule finds about a third of what the paid screen would. The page says less than it could, never something wrong.
- The nightly build walks `news_story` too, because a rebuild of `news_item` drops its foreign key.

## Neutrality and privacy

- **Content safety:** the not-for-a-general-audience words and the private-name gate run in `place_local_news`, and the API's name gate runs
  again. `tests/db/test_local_news_nightly_5673.py` sends an unsafe, a private-name and a football headline from the feed to the
  served table, and none gets there.
- **Candidates:** a headline about running, being elected or a candidate is ruled out.
- **Scraping:** names `open-navigator`, robots.txt first, one feed at a time, three seconds per host, and a 403, 429 or bot check stops the
  host for the night. No article page is opened. Logs hold counts only.
- **Stored rows:** headlines are only added or refreshed in bronze. Nothing is removed.

## Verification

- After merging `main`: 185 Python tests (8 files) and 100 web tests pass.
- Read: the loader, the job, the units, the word rule, both tables, the route and the workflow.
- The job hasn't run on this machine yet. Its first run comes after the merge, and is reported on the issue.
