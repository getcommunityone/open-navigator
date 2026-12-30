---
pr: 5734
issue: 5707
branch: fix/5707-meeting-twice
title: "fix(dbt): an Open Publica meeting takes the day its government lists, so a town shows it once (#5707)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: 993e6174417d2cd275ce14a118bbd96897093360
verdict: approve
---

## Summary

A meeting that only Open Publica dates, one day late, takes the day the government's own listing gives. A town's list then shows it once instead of twice.

## Scope of Change

- New table `int_openpublica_meeting__platform_date` (primary key `meeting_id`).
- `meeting_source_map` and `place_platform_meeting` use that day.
- The Open Publica nightly builds the new table before `meeting_source_map`.
- Contracts, schema files and three docs pages.

## CI Status

The first run failed one repository rule: exclude rows with plain `NOT EXISTS` checks, not `IN (a, b)`. Fixed; the result is the same.

The local rebuild then found a gap CI could not: the two dbt unit tests of `meeting_source_map` did not name the new table,
so dbt skipped the model. Fixed, and `tests/test_dbt_unit_test_inputs_5707.py` now checks this for every model.

## Findings

- 🔴 Blocking: none.
- 🟡 Should fix: none.
- 🔵 Nits: nothing rebuilds `place_platform_meeting` nightly, as before this change, so a new correction reaches a town's list at its next build.

## Neutrality and privacy

No text about people is added or served. Open Publica's own date stays in `openpublica_meeting_date` and `source_meeting_date`.

## Verification

- `pytest tests/test_dbt_statistics_and_time_limit_3697.py tests/db/test_openpublica_dates_5709.py tests/db/test_platform_meeting_key_5716.py`: 47 passed.
- Dry run on the local warehouse, 30 December 2026: 235 meetings in 39 places, read by hand.
- The local rebuild built the new table; the models after it are being rebuilt with the fix.
