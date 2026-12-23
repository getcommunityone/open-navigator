---
pr: 5151
branch: feat/2564-hospital-structure
title: "feat(dbt): hospital_structure mart, one building per HIFLD hospital"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: github-actions
head_sha: b5535f8bb9d2dba20a7b7a9843059a09a2ef6109
verdict: approve
---

# PR Review: feat(dbt): hospital_structure mart, one building per HIFLD hospital

## Summary

Automated review (#648) for PR #5151 on `feat/2564-hospital-structure`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/hospital_structure.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_hospital_structure.yml`
- `dbt_project/models/marts/hospital_structure.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/data_centers/_schema_stg_data_centers.yml`
- `dbt_project/models/staging/data_centers/stg_hospital_structure_candidate.sql`
- `web_docs/docs/data-sources/citations.md`
- `web_docs/docs/development/data-center-sites.md`

## CI Status

See the PR checks on `b5535f8bb9d2`.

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
