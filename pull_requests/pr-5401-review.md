---
pr: 5401
branch: feat/2549-health-care-access-rescue
title: "feat(health): county health care access index loaders, staging, and mart (#2549)"
author: jcbowyer
reviewed_at: 2026-12-26
reviewer: github-actions
head_sha: 5b333490f545a31c3cf20a7fa6368d8e60caa72e
verdict: approve
---

# PR Review: feat(health): county health care access index loaders, staging, and mart (#2549)

## Summary

Automated review (#648) for PR #5401 on `feat/2549-health-care-access-rescue`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/county_health_care_access.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_county_health_care_access.yml`
- `dbt_project/models/marts/county_health_care_access.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_hifld__hospital.sql`
- `dbt_project/models/staging/stg_nppes__dentist.sql`
- `dbt_project/models/staging/stg_samhsa__treatment_facility.sql`
- `dbt_project/models/staging/stg_zip_primary_county.sql`
- `packages/ingestion/src/ingestion/hifld/locations.py`
- `packages/ingestion/src/ingestion/nppes/__init__.py`
- `packages/ingestion/src/ingestion/nppes/dentists.py`
- `packages/ingestion/src/ingestion/samhsa/__init__.py`
- `packages/ingestion/src/ingestion/samhsa/treatment_facilities.py`
- `packages/ingestion/tests/test_hifld_locations_pipeline.py`
- `packages/ingestion/tests/test_nppes_samhsa_parsing.py`
- `web_docs/docs/data-sources/health-care-access-index.md`

## CI Status

See the PR checks on `5b333490f545`.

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
