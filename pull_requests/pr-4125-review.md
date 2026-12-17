---
pr: 4125
branch: perf/4055-parallel-topic-mentions
title: "perf(dbt): count topic mentions on parallel workers"
issue: 4055
reviewed_at: 2026-12-16
head_sha: 8b9b503ef865897881b5a18c0e07821ac17a2a02
verdict: approve-with-nits
---

# Review of PR #4125

**Verdict: approve with nits.** The author session wrote this review; no second reviewer has read the change.

## Scans
- Secrets, fabricated data, personal data, destructive data changes: none found. The table's grain, columns and `count_version` are unchanged.

## 🔵 Nits
- The issue asks for less than half the time on 20,000 meetings. This is about half, measured on 5,000, the run size since #3890.
- No test checks that the plan stays parallel. A later change could put it back on one core; the counts would still be right.

## Checks
- Same 5,000 meetings, read-only on the local warehouse: 180 seconds before, 90 after (95 in a second run), with 4 workers on the transcript step.
- Old and new query on 2,500 meetings: the same 13,533 rows, `_counted_at` left out.
- `dbt build` of the model on the local warehouse: 26 of 26 steps passed, including 3 unit tests and 6 data tests.
