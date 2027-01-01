---
pr: 5994
issue: 5887
branch: fix/5887-leaders-count-on-db-error
title: "fix(search): a database error leaves the officials count out instead of showing 0"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: claude-code (self-review)
head_sha: 4c0da030858fa6319811f0107ceb4c4bbf7c4b90
verdict: approve-with-nits
---

# PR Review: a database error leaves the officials count out instead of showing 0

## Summary

A failed officials count is left out of the search totals, where it used to read 0 and be kept.

## Checked

- The new test failed before the fix and passes now. It checks the total, the cache flag and the hour-long count cache.
- Whole suite: 15,632 passed, 120 skipped. One test fails in this container on `main` too (its background shell ignores the interrupt the test sends); it passes run normally.
- `unified_search` already handles a count that raises: it drops the key and marks the answer degraded.
- Scans: no secrets, no served made-up data (test data is invented), no personal data.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None here. #5992 covers 13 other counts in the same file with the same fault.

### 🔵 Nit (Minor)

None.
