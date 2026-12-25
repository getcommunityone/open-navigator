---
pr: 5329
branch: fix/5272-withhold-private-shelter-locations
title: "fix(shelters): propagate location_withheld and broaden DV patterns"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: github-actions
head_sha: 9f3beb59813a6c0e9d5801f6d0208bde921c0a33
verdict: approve
---

# PR Review: fix(shelters): propagate location_withheld and broaden DV patterns

## Summary

Automated review (#648) for PR #5329 on `fix/5272-withhold-private-shelter-locations`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/homeless_resource.sql`
- `tests/test_homeless_resource_privacy_5272.py`

## CI Status

See the PR checks on `9f3beb59813a`.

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
