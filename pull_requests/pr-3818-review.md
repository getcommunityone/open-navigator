---
pr: 3818
branch: chore/2884-serve-grants-workforce-keyword
title: "chore(serving): add grants_workforce_keyword to the prod serving sync"
author: claude (cloud worker 8, round 2)
reviewed_at: 2026-12-15
reviewer: claude (self-review against .claude/review-rubric.md)
verdict: approve
---

# PR Review: chore(serving): add grants_workforce_keyword to the prod serving sync

## Summary

Closes #2884. The PR adds one name to `CIVIC_SERVING`, with a test and a docs line. It doesn't run a publish, so the
merge stays out of the owner-only "publishes outside this repo" exception: the owner still runs every publish. It
touches no dbt (`publish_public_serving` already lists the seed).

## Scans

- **Secrets, personal data, fabricated data, destructive changes:** none. The seed holds public keyword phrases.

## Findings

### 🔴 Blocking
None.

### 🟡 Should fix
None.

Checked:
- `test_lists_do_not_overlap` still passes, so the name is in exactly one list.
- The size is negligible against the Neon budget.

## Nits
None.

## Checks
- 9 passed across the new test and the two existing list tests.
