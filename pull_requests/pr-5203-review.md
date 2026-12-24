---
pr: 5203
branch: feat/2928-zip-special-districts
title: "feat(lookup): list the special districts that serve a ZIP, by boundary, in CO, TX and WA"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: 8904d7a9fe0bed1b99249ff629b2a0da3c357987
verdict: approve
---

# PR Review: feat(lookup): list the special districts that serve a ZIP, by boundary, in CO, TX and WA

## Summary

Automated review (#648) for PR #5203 on `feat/2928-zip-special-districts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/zip_lookup.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/zip_special_district_overlap.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/intermediate/int_census_block_point_2020.sql`
- `dbt_project/models/marts/_schema_special_district_boundary.yml`
- `dbt_project/models/marts/_schema_zip_special_district_overlap.yml`
- `dbt_project/models/marts/special_district_boundary.sql`
- `dbt_project/models/marts/zip_jurisdiction_overlap.sql`
- `dbt_project/models/marts/zip_special_district_overlap.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_census__block_point_2020.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/ingestion/src/ingestion/census/block_points.py`
- `packages/ingestion/src/ingestion/sources/registry.yaml`
- `packages/ingestion/tests/test_census_block_points_2928.py`
- `tests/test_api_zip_lookup_route_2927.py`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/special-district-boundaries-survey.md`
- `web_docs/docs/development/zip-lookup-by-boundary.md`

## CI Status

See the PR checks on `8904d7a9fe0b`.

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
