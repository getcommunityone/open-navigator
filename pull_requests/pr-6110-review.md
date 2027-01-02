---
pr: 6110
issue: 5992
branch: fix/5992-search-counts-on-db-error
title: "fix(search): a database error no longer shows 0 for 13 kinds of result"
author: jcbowyer
reviewed_at: 2027-01-02
reviewer: claude-code (self-review)
head_sha: 1e72dc2dbe2046b87cb170a195f9e0c58edf615f
verdict: approve-with-nits
---

# PR Review: a database error no longer shows 0 for 13 kinds of result

## Summary

Thirteen search counts raise when the database fails, so their total is left out and the answer isn't kept. They used to read 0.

## Checked

- The new tests cover every count function in the file and failed before the fix.
- Whole Python suite: 15,887 passed, 120 skipped, 2 failed. Both also fail on `main`: #6109, and one that fails only when the suite is started in the background (it passes run directly).
- Every caller was checked: each one handles a count that raises.
- A table this site doesn't publish leaves its total out without marking the answer as failed, so the spelling retry and the cache still work.
- Scans: no secrets, no served made-up data (test data is invented), no personal data.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None. Not tried against a real restart.

### 🔵 Nit (Minor)

- News with a missing table still answers 0, because the news search handles that itself.
