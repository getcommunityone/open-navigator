---
pr: 2290
branch: feat/2285-homeless-resources
title: "feat(shelters): homeless shelters, food pantries and health centers with service tags"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 4d0aa4caa3e77b33f8da1ee9cdfc437ee404945c
verdict: approve
---

# PR Review: feat(shelters): homeless shelters, food pantries and health centers with service tags

## Summary

Automated review (#648) for PR #2290 on `feat/2285-homeless-resources`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/_schema_homeless_resource.yml`
- `dbt_project/models/marts/homeless_resource.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/shelters/_schema_stg_shelters.yml`
- `dbt_project/models/staging/shelters/stg_hrsa__health_center_site.sql`
- `dbt_project/models/staging/shelters/stg_shelter_directory__listing.sql`
- `packages/ingestion/src/ingestion/shelters/__init__.py`
- `packages/ingestion/src/ingestion/shelters/directory.py`
- `packages/ingestion/src/ingestion/shelters/hrsa.py`
- `packages/ingestion/tests/test_shelters.py`
- `web_docs/docs/data-sources/homeless-resources.md`

## CI Status

See the PR checks on `4d0aa4caa3e7`.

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
