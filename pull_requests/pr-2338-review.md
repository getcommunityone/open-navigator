---
pr: 2338
branch: feat/2310-gov-shelter-layers
title: "feat(shelters): add government open-data shelter layers to homeless_resource"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: a42714997c657dad5686d1353e90f9fde0c9f4dd
verdict: approve
---

# PR Review: feat(shelters): add government open-data shelter layers to homeless_resource

## Summary

Automated review (#648) for PR #2338 on `feat/2310-gov-shelter-layers`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/homeless_resource.odcs.yaml`
- `dbt_project/models/marts/_schema_homeless_resource.yml`
- `dbt_project/models/marts/homeless_resource.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/shelters/_schema_stg_shelters.yml`
- `dbt_project/models/staging/shelters/stg_shelter_open_data__feature.sql`
- `dbt_project/seeds/_schema_shelter_open_data_layer.yml`
- `dbt_project/seeds/shelter_open_data_layer.csv`
- `packages/ingestion/src/ingestion/shelters/open_data.py`
- `packages/ingestion/tests/test_shelters_open_data.py`
- `web_docs/docs/data-sources/homeless-resources.md`

## CI Status

See the PR checks on `a42714997c65`.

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
