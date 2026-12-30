---
pr: 5654
issue: 5618
branch: fix/5618-remove-bot-check-scraper
title: "fix(scrapers): remove the eBoard scraper made to pass a bot check"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude-code (self-review)
head_sha: c28f448e9e17d9b875e03426422e627b8182f64c
verdict: approve-with-nits
---

# PR Review: remove the eBoard scraper made to pass a bot check

## Summary

The scraper made to pass eBoard's bot check is gone, its docs page now says what we do and when we stop, and a document
without a date no longer gets today's.

## Checked

- 5 of the 8 new cases failed before the fix; all pass now.
- Whole suite: 13,597 passed, 117 skipped.
- Nothing imported or called the deleted file. The reader we use, `scrapers.platforms.eboard`, is unchanged.
- Every reader of `meeting_date` after the parser accepts an empty one, the email draft included.
- Scans: no secrets, no served made-up data (test data is invented), no personal data.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None here. #5652 covers the pages and the script that still teach passing the same check with saved cookies.

### 🔵 Nit (Minor)

- `selenium` stays in the requirements files. Whether anything still needs it wasn't checked.
