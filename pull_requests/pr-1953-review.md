---
pr: 1953
branch: fix/1066-committee-jurisdiction-label
title: "fix(officials): label bare-county state legislature committees as legislative delegations"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: ecc4c157e98a920576d8d930a7f11eb683ca6dcf
verdict: approve
---

# PR Review: fix(officials): label bare-county state legislature committees as legislative delegations

## Summary

Automated review (#648) for PR #1953 on `fix/1066-committee-jurisdiction-label`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/staging/stg_openstates__official.sql`
- `dbt_project/tests/assert_committee_not_bare_county_jurisdiction.sql`
- `tests/db/test_officials_committee_label_1066.py`

## CI Status

See the PR checks on `ecc4c157e98a`.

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
