---
pr: 5206
branch: fix/2049-policy-decision-dates
title: "fix(dbt): date policy decisions from the transcript when the catalog has no date"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: claude-code
head_sha: 4d997607728da77ddd13df406fc2b07158633b4f
verdict: approve-with-nits
---

# PR Review: date policy decisions from the transcript when the catalog has no date

## Summary

`event_policy_decision` falls back to the transcript's date when the video catalog has none, so it can be rebuilt without
losing dates. Reviewed by the session that wrote it, not an independent reviewer.

## Checked

- **Dates.** No decision lost a date in the comparison of old and new rows. Where the catalog has none and the old table
  had one, the transcript's date agreed in 1,227 of 1,227 videos. The 16 most common changes match the meetings' titles.
- **Limits.** The fallback uses the same limits as the catalog (1990 to tomorrow); a typo year stays blank (unit test and
  `test_event_policy_decision_dates_1998.py`).
- **Grain.** One transcript row per video for these videos, grouped as well, so the join can't add rows. 13,677 rows,
  13,677 distinct keys.
- **Cycle.** `event_documents` doesn't read this table; the build runs.
- **Rebuild.** PASS=25. The old table is saved in `data/cache/batch_jobs/policy_decision_2049/before.csv.gz`.

## Nits

- 42 decisions from 9 videos lose a place that was probably right, because the table that fills blank catalog places
  (`int_event_youtube__jurisdiction_resolved`) was last built on 2026-11-28. A separate issue covers it, and rebuilding this
  table afterwards brings them back.
- Three tables that read this one were not rebuilt, so their counts follow at their next build.
