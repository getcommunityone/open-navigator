---
pr: 5075
branch: fix/4841-rekey-stale-decisions
title: "fix(dbt): give the older of two decisions that share an id its own"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: claude-code
head_sha: 8345fdaa4e14b70612c74187cb2ed109c326e616
verdict: approve-with-nits
---

# PR Review: fix(dbt): give the older of two decisions that share an id its own

Read by an independent reviewer, then each finding was checked against the code and the local warehouse.

## Scans

Secrets, fabricated data, personal data, privacy, neutrality: nothing found. Data change: 70 decisions and the rows that describe them get a new id; no row is deleted. The owner approved it on 2026-12-21.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

- Fixed here: `instance_id` in `bronze_question_instance` and `question_instance` is built from `source_id` and was left on the shared id, so a later clustering run could have undone the move. The macro now recomputes it. Run locally: 19 rows in each table, and all 3,574 decision rows in bronze match the formula. No argument row pointed at the 19.
- Checked, no change: `event_decision_place_id` uses the same formula as `event_decision_place.sql`.
- Checked, no change: the header says most of these tables are `protected_after_drop`. `dbt ls` shows the tag on all but `int_civic__decision_place` and `weekly_edition_item`.

### 🔵 Nit (Minor)

- Fixed here: the header says when the older decisions get scores of their own.
- The explicit transaction was checked: without `begin`, `run_query` commits each statement, and the temporary table was gone by the next one.
- Loading `event_decision` again from bronze would bring the shared keys back. It is append-only with `full_refresh=false`.
- `event_topic` still has the 9 duplicate keys noted on #4841.

## Verdict

Approve with nits.
