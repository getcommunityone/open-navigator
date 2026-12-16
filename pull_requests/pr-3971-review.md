---
pr: 3971
branch: fix/3827-state-aggregate-temp-space
title: "fix(dbt): site counts build under the disk cap and keep their counties"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: ac49bf3fbb608ce6dd5282fa0aad81ffe4f4011a
verdict: approve
---

# PR Review: fix(dbt): site counts build under the disk cap and keep their counties

## Summary

Automated review (#648) for PR #3971 on `fix/3827-state-aggregate-temp-space`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/int_nonprofits_unified.sql`
- `dbt_project/models/marts/jurisdiction_state_aggregate.sql`
- `dbt_project/tests/assert_nonprofits_keep_their_counties.sql`
- `tests/db/test_state_aggregate_leader_counts_3827.py`
- `web_docs/docs/dbt/stats-pipeline.md`
- `web_docs/docs/development/dbt-warehouse-performance.md`

## CI Status

See the PR checks on `ac49bf3fbb60`.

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
