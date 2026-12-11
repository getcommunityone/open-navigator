---
pr: 3164
branch: fix/3162-name-filter-runs
title: "fix(dbt): quote name filter proves a run locally, reads governments only, checks official quotes (#3162)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 24b8402c58f318c90729cac72e475479b05439ba
verdict: approve
---

# PR Review: fix(dbt): quote name filter proves a run locally, reads governments only, checks official quotes (#3162)

## Summary

Automated review (#648) for PR #3164 on `fix/3162-name-filter-runs`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/meeting_reading_name_filter.sql`
- `dbt_project/models/marts/meeting_reading_side.sql`
- `dbt_project/tests/assert_meeting_reading_name_filter_fixtures.sql`
- `web_docs/docs/development/meeting-reading-tables.md`

## CI Status

See the PR checks on `24b8402c58f3`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**
