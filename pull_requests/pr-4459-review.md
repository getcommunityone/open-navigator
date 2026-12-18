---
pr: 4459
branch: cursor/fix-4191-question-occurred-at-c8ad
title: "fix(dbt): use meeting date for question_instance.occurred_at (#4191)"
author: cursor-agent
reviewed_at: 2026-12-18
reviewer: coordinator
verdict: approve
---

# PR Review: fix(dbt): use meeting date for question_instance.occurred_at (#4191)

## Summary

Fixes #4191 by resolving `question_instance.occurred_at` for local decisions from
`event_meeting` (meeting_date / event_date) in `stg_question_instance`, instead of the
bronze extraction timestamp. Schema and ODCS descriptions match the contract. SQL unit
tests prove a late extraction still surfaces the meeting day; API tests assert rollup
dates come from `qi.occurred_at`. Verdict: **approve**.

## Scope of Change

- Files changed: 8 (+review) — dbt staging/marts schema, ODCS, API + db tests
- Areas touched: dbt_project / api tests / tests/db
- Commits: `eaee3b8cf` fix(dbt): use meeting date for question_instance.occurred_at (#4191)
- Range reviewed: `ab5868833..HEAD`

## CI Status

| Check | Status |
|---|---|
| Required checks | Pending at review time — subscribe and re-check before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean
- Fabricated data in served path: clean (test fixtures only)
- Personal data: clean
- Destructive / bulky data changes: clean
- Nonprofit / neutrality: n/a

## Strengths

- Fix sits in dbt staging (medallion): bronze keeps extraction provenance; public mart gets decision date.
- Same meeting-date coalesce pattern as `int_civic__item_signals`.
- Regression test uses extraction months after the meeting — exactly the Done when case.
- API field names unchanged (`first_occurred_at` / `last_occurred_at` / `occurred_at`).

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- Bronze clustering loaders still write `extracted_at` into `occurred_at`; acceptable for this issue (prefer dbt). A later cleanup could write meeting date at load time for bronze fidelity.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Closes #4191; branch `cursor/fix-4191-…-c8ad` |
| Conventional Commits | yes | |
| dbt for transformations | yes | |
| No fabricated data | yes | |
| Calendar years | n/a | timestamps, not year labels |
| Tests | yes | db unit + API |

## Test Coverage

- Local: `pytest` on `test_api_policy_questions.py`, `test_stg_question_instance_dedupe_2007.py`, `test_stg_question_instance_occurred_at_4191.py` → 29 passed
- `dbt parse` / `dbt run` not run here (no warehouse `profiles.yml`); SQL exercised via jinja-rendered Postgres unit tests

## Verdict

**approve** — ready to merge once required CI is green and #4453 has unblocked the `cursor/…-c8ad` branch convention check if still needed.
