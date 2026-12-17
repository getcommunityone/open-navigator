---
pr: 4391
branch: fix/4281-food-pantry-evidence
title: "fix(dbt): list a place as a food pantry only when its record says so"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: ca5b20bd26384203fe88456ed19c2fb6cf1f27fc
verdict: approve
---

# PR Review: fix(dbt): list a place as a food pantry only when its record says so

## Summary

Automated review (#648) for PR #4391 on `fix/4281-food-pantry-evidence`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/homeless_resource.odcs.yaml`
- `dbt_project/macros/name_says_food.sql`
- `dbt_project/models/marts/_schema_homeless_resource.yml`
- `dbt_project/models/marts/homeless_resource.sql`
- `dbt_project/models/staging/shelters/_schema_stg_shelters.yml`
- `dbt_project/models/staging/shelters/stg_hsds__service_location.sql`
- `dbt_project/tests/assert_homeless_resource_care_provider_not_food.sql`
- `dbt_project/tests/assert_name_says_food_examples.sql`
- `web_docs/docs/data-sources/homeless-resources.md`

## CI Status

See the PR checks on `ca5b20bd2638`.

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
