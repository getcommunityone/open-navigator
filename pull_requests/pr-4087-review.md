---
pr: 4087
title: "perf(dbt): rebuild only new or changed filings in the grant tables"
issue: 4054
head: 773c67890
verdict: approve-with-nits
hold: owner
---

# Review of PR #4087

**Verdict: approve with nits. Hold for the owner:** the PR adds steps that delete outdated grant rows. The author session wrote this review; no second reviewer has read the change.

## Scans
- Secrets, fabricated data in a served path, personal data: none found.
- Destructive data changes: dbt hooks delete rows from `int_grants__line`, `grant` and `company_grant`. The owner agreed to this design on 2026-12-16. A run stops and rolls back when more than 10% of filings or grants would go. Bronze is never changed, so the tables can be rebuilt.

## 🟡 Should fix (after merge, before relying on it)
- The delete and insert steps have not run on the real warehouse. Only the read-only query that finds changed filings has: 342 seconds, down from 687, for 664,156 filings and 10,298,670 lines. Record the full run time, and compare the incremental rows with a build from scratch, on #4054.
- `int_grants__line` needs one build from scratch after the merge, because the current table has no `filing_key` column.

## 🔵 Nits
- `line_rules` in `macros/incremental_grants.sql` must be raised by hand when the staging cleaning or `is_same_charity` changes. Nothing checks that.
- The new test needs Postgres server programs and dbt, so CI may skip it. It takes about 3 minutes locally.

## Checks
- `test_incremental_grants_4054.py`: 2 passed locally, run again after the query change. `packages/hosting/tests` and `test_odcs.py`: 202 passed. ODCS contracts are current.
