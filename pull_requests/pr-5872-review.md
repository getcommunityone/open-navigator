---
pr: 5872
issue: 5728
branch: fix/5728-archive-catalog-wrong-answer
title: "fix(ingestion): an archive.org page that answers another query is not saved"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code (self-review)
head_sha: e7cce4d4a63cba04c3bdbeacad517b32817ff52f
verdict: approve-with-nits
---

# PR Review: an archive.org page that answers another query is not saved

## Summary

Every page of the archive.org catalog read is checked against the query before it is saved, and the run stops on one that doesn't fit.

## Checked

- The new tests failed before the fix. They show the right page is written, the wrong one isn't, and the saved position stays.
- Whole suite: 14,932 passed, 118 skipped.
- The extra field asked for (`publicdate`) is checked only; the table is unchanged.
- No scraping rule changes: same host, same pace, same name, same stops.
- Scans: no secrets, no served made-up data (test data is invented), no personal data.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None. The first nightly run after the merge is worth a look, since nothing was fetched from archive.org here.

### 🔵 Nit (Minor)

- Up to 1 item in 100 may be outside the query. A stricter limit could stop the night over one odd record.
- The media type is part of the query and isn't checked: the issue names collection, date and date added.
