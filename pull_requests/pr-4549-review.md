---
pr: 4549
branch: feat/2623-cms-hospitals
title: "feat(health): hospitals from CMS Hospital General Information (#2623)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 83a414fb41ee43df320bfdb7c03275ffface0230
verdict: approve
---

# PR Review: feat(health): hospitals from CMS Hospital General Information (#2623)

## Summary

Automated review (#648) for PR #4549 on `feat/2623-cms-hospitals`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/hospital.odcs.yaml`
- `dbt_project/contracts/hospital_ed_time.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_hospital.yml`
- `dbt_project/models/marts/_schema_hospital_ed_time.yml`
- `dbt_project/models/marts/hospital.sql`
- `dbt_project/models/marts/hospital_ed_time.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_cms__hospital_general.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/ingestion/src/ingestion/cms/hospitals.py`
- `packages/ingestion/tests/test_cms_hospitals_2623.py`
- `web_docs/docs/data-sources/citations.md`
- `web_docs/docs/development/hospitals-cms.md`

## CI Status

See the PR checks on `83a414fb41ee`.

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
