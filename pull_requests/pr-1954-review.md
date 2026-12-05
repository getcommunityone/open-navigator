---
pr: 1954
branch: fix/1227-health-orgs-not-church
title: "fix(mdm): reclassify religious-order health systems and hospitals out of church"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: fdbb5473f628902906834de952189dc86a776b82
verdict: approve
---

# PR Review: fix(mdm): reclassify religious-order health systems and hospitals out of church

## Summary

Automated review (#648) for PR #1954 on `fix/1227-health-orgs-not-church`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/is_healthcare_org_name.sql`
- `dbt_project/models/marts/mdm_organization.sql`
- `dbt_project/models/staging/stg_hifld__location.sql`
- `dbt_project/models/staging/stg_locations__org.sql`
- `dbt_project/tests/assert_mdm_organization_no_health_system_as_church.sql`
- `tests/db/test_mdm_organization_church_health_1227.py`

## CI Status

See the PR checks on `fdbb5473f628`.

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
