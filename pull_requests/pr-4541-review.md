---
pr: 4541
branch: feat/3117-places-zcta
title: "feat(survey): CDC PLACES ZIP-area estimates in bronze and survey_zcta_estimate (#3117)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 053d04ea9b0d3e45a80eacdf52f956425247a5ad
verdict: approve
---

# PR Review: feat(survey): CDC PLACES ZIP-area estimates in bronze and survey_zcta_estimate (#3117)

## Summary

Automated review (#648) for PR #4541 on `feat/3117-places-zcta`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/survey_zcta_estimate.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_survey_zcta_estimate.yml`
- `dbt_project/models/marts/survey_zcta_estimate.sql`
- `dbt_project/models/staging/_sources_survey.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_cdc_places_zcta.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/ingestion/src/ingestion/cdc/places.py`
- `packages/ingestion/tests/test_cdc_places_zcta_3117.py`
- `web_docs/docs/development/topic-map-survey-layer.md`

## CI Status

See the PR checks on `053d04ea9b0d`.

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
