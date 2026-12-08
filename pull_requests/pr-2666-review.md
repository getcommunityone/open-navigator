---
pr: 2666
branch: feat/2557-data-center-structures
title: "feat(data-centers): building outlines for data center sites from USA Structures"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: fb92ebeed4676c9610e2a9010923f54af6e5d343
verdict: approve
---

# PR Review: feat(data-centers): building outlines for data center sites from USA Structures

## Summary

Automated review (#648) for PR #2666 on `feat/2557-data-center-structures`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/data_center_site_structure.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_data_center_site_structure.yml`
- `dbt_project/models/marts/data_center_site_structure.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/data_centers/_schema_stg_data_centers.yml`
- `dbt_project/models/staging/data_centers/stg_data_center_structure_candidate.sql`
- `dbt_project/models/staging/data_centers/stg_usa_structure.sql`
- `packages/ingestion/src/ingestion/data_centers/structures.py`
- `packages/ingestion/tests/test_data_center_structures.py`
- `web_docs/docs/data-sources/citations.md`
- `web_docs/docs/development/data-center-sites.md`
- `web_docs/docs/development/data-center-source-review.md`

## CI Status

See the PR checks on `fb92ebeed467`.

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
