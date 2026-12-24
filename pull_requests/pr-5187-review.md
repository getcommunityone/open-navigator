---
pr: 5187
branch: feat/2297-conversion-event-daily
title: "feat(dbt): conversion_event_daily mart over bronze_conversion_event"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: coordinator (overnight agent), after the automated heuristic review
verdict: approve-with-nits
---

# PR Review: feat(dbt): conversion_event_daily mart over bronze_conversion_event

## Summary
Step 6a of #2297: a dbt source for `bronze.bronze_conversion_event` and the `conversion_event_daily` mart, counts only, with an enforced contract, PK `conversion_event_daily_id` and a nullable FK to `jurisdictions`. `dbt parse` and `compile` pass and the new test passes. It reads only the identity-free columns, shows no fabricated numbers, and a step with no events has no row. Approved with nits.

## Scope of Change
- Files changed: 5 (+169 / -0)
- Areas touched: dbt_project, tests, web_docs
- Commits: a07412eee feat(dbt): conversion_event_daily mart over bronze_conversion_event (#2297)
- Range reviewed: `origin/main..a07412eee`

## CI Status
See the PR checks; required checks are read before merge.

## Scans
- Secrets: clean. Fabricated data: clean (no served-path constants). Personal data: clean (no identity columns; meeting_id and calendar are not read). Destructive changes: none (new model only; nothing rebuilt).

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nit
- The mart was not built (`dbt run`): the bronze table is created lazily by the API and may be absent locally. The owner runs it once events exist.
- Step 6b (mirror and funnel page in agile-navigator) and step 5 (site UI) stay open under #2297.

## Verdict
**approve-with-nits**
