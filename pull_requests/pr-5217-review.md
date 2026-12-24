---
pr: 5217
branch: perf/5215-openpublica-lookup
title: "perf(api): find Open Publica's copy of a meeting by its key"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: claude-code
head_sha: 836a919f543823982ec775d4bd04966522b09a28
verdict: approve
---

# PR Review: find Open Publica's copy of a meeting by its key

## Summary

Two joins now compare the bare `meeting_id` column, so they use its primary key. Reviewed by the session that wrote it, not
an independent reviewer.

## Checked

- **Same answers.** All 67,206 Open Publica rows in the map match the same meeting with either form.
- **Rows from other sources.** Both queries filter on `source = 'openpublica'`, and a cut ID from another source matches no
  meeting.
- **Plan.** `EXPLAIN` shows a primary key lookup in place of a full table scan.
- **Test.** It pins the join in both files, and fails if the old form returns. 160 related tests pass.

No findings.
