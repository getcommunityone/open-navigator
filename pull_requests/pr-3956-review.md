---
pr: 3956
branch: perf/3903-saved-batch-summary
title: "perf(batch-jobs): the first load after an API restart answers at once from the saved summary"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: Claude Code (local session)
head_sha: bf0b46e9b6e93db32f26a338224d2d11bffa0231
verdict: approve
---

# PR Review: perf(batch-jobs): the first load after an API restart answers at once from the saved summary

## Summary

After an API restart, the Batch jobs page shows the last saved numbers at once, with their time, while new counts run. The
first answer took 9.32 seconds before and 0.01 seconds after. A separate read-only reviewer read the diff.

## Findings

- 🔴 Blocking: none.
- 🟡 Should fix, fixed: if the new count failed, the page kept saying "Updating…". The API now sends `update_failed`, and
  the page says it couldn't update and to reload (tests for both).
- 🔵 Nit, left: the saved file can be up to a minute behind. The page shows its time.

## Checks

- The cohort in the file name comes from a fixed list, the file is replaced in one step, and a damaged, old-format or
  week-old file is ignored.
- Batch job tests and the page's unit tests pass, and the type check is clean. The new tests fail without the fix.

## Scans

Secrets, fabricated data, personal data and destructive data changes: clean.

## Verdict

approve. CI was still queued when this was written: merge only when the required checks pass.
