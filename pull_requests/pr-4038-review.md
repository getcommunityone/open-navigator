---
pr: 4038
branch: fix/4037-dc-position-unit-test-columns
title: "fix(dbt): give data_center_meeting_position's unit tests the two columns it now reads"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: Claude Opus 5.5 (the author session)
verdict: approve
---

# PR Review: unit test inputs for data_center_meeting_position

## Summary
Adds two null columns to the empty `int_data_center__public_comment` input of three unit tests, matching what the model
reads since #3799. The inputs have no rows, so no expected result changes. The three unit tests pass locally.

## Scope of Change
- Files changed: 1
- Areas touched: dbt_project (tests)

## Scans (secrets, fabricated data, personal data, destructive data changes)
All clean: test inputs only.

## Findings
- Blocking: none
- Nits: none
