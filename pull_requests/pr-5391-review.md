---
pr: 5391
branch: fix/5272-withhold-private-shelter-locations
title: "fix(shelters): add read-time private shelter withholding and dbt propagation test (#5272)"
author: jcbowyer
reviewed_at: 2026-12-26
reviewer: github-actions
head_sha: f0697d986fb58132d0c5b733ba2b8bf8532b23c3
verdict: approve
---

# PR Review: fix(shelters): add read-time private shelter withholding and dbt propagation test (#5272)

## Summary

Automated review (#648) for PR #5391 on `fix/5272-withhold-private-shelter-locations`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/homeless_resources.py`
- `dbt_project/tests/assert_homeless_resource_withheld_propagated_5272.sql`
- `tests/test_api_homeless_resources_withhold_5272.py`

## CI Status

See the PR checks on `f0697d986fb5`.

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
