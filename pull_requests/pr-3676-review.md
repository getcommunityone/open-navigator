---
pr: 3676
branch: perf/3675-meeting-reading-materialize-ctes
title: "perf(dbt): materialize cut, filtered and state_allow in meeting_reading_side and _turn"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 51b8fd6e03553019936a4e12742cd63ed44834a9
verdict: approve
---

# PR Review: perf(dbt): materialize cut, filtered and state_allow in meeting_reading_side and _turn

## Summary

Automated review (#648) for PR #3676 on `perf/3675-meeting-reading-materialize-ctes`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/meeting_reading_name_filter.sql`
- `dbt_project/models/marts/meeting_reading_side.sql`

## CI Status

See the PR checks on `51b8fd6e0355`.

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
