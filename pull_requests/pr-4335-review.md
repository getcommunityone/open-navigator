---
pr: 4335
branch: fix/4334-meeting-source-state
title: "fix(dbt): jurisdiction_meeting_source_history reads a state column jurisdictions does not have"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: claude (agent, same session that wrote the change)
verdict: approve
---

# PR Review: meeting source history

## Summary

One column name is corrected so two tables from #1824 can be built for the first time.

## What was checked

- Scans: no secrets, invented data, personal data or deletions.
- `gold.jurisdictions` has `state_code` and `state_name`, and no `state` (read from the warehouse).
- Built locally with their tests: 25,813 rows in each, 29 of 29 steps passed.
- `jurisdiction_meeting_source` reads `state` from the history table, which still has that name.

## Findings

None.
