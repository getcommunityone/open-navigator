---
pr: 2287
branch: fix/2286-rewrite-batch-split
title: "fix(openpublica): rewrite submit splits into batches under the size limit and never resends a pending meeting"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: claude-opus-5-5
head_sha: 7dd6b6f2a8dc8f948d72756b8fecc7dc130c1a1c
verdict: approve
---

# PR Review: rewrite submit splits into batches and never resends a pending meeting

## Summary

`submit` now cuts the requests into batches of at most 100,000 requests and ~200 MB, under the Batch API's 256 MB
cap, and records each batch with its meeting ids. `select_sql` skips meetings in an uncollected batch, so a crash
mid-submit or a second submit before collect can't pay twice.

## Scans

- Secrets, fabricated data, personal data: none. Destructive changes: none (CREATE / ADD COLUMN IF NOT EXISTS only).

## Checks

- Each batch is recorded and committed right after it is created, so a crash between batches leaves the earlier
  ones collectable and excluded from a re-run.
- 23 tests pass (split by size, by count, order kept, the skip); ruff clean. Dry run: 3 batches for 64,575 requests.
- This PR starts no paid run itself. The owner said yes to the full rewrite on 2026-12-07; it was submitted from this
  branch's code.

No findings.
