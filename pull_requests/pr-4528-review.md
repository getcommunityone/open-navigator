---
pr: 4528
branch: feat/4404-legislative-districts
title: "feat(places): state house, state senate and US House district for any point (#4404)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: d8f030a23d1670fa0c66acfa7cb22b1f406732f7
verdict: approve
---

# PR Review: feat(places): state house, state senate and US House district for any point (#4404)

## Summary

Automated review (#648) for PR #4528 on `feat/4404-legislative-districts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/main.py`
- `api/routes/legislative_districts.py`
- `dbt_project/contracts/legislative_district.odcs.yaml`
- `dbt_project/contracts/legislative_district_member.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/legislative_district_key.sql`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_legislative_district.yml`
- `dbt_project/models/marts/legislative_district.sql`
- `dbt_project/models/marts/legislative_district_member.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/census_boundary/_schema_stg_census_boundary.yml`
- `dbt_project/models/staging/census_boundary/stg_census_boundary.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/ingestion/src/ingestion/census/boundaries.py`
- `packages/scrapers/src/scrapers/census/download_census_shapefiles.py`
- `tests/test_api_legislative_districts_4404.py`
- `web_app/src/components/bodies/CouncilDistrictFinder.tsx`
- `web_app/src/components/bodies/LegislativeDistrictFinder.test.tsx`
- `web_app/src/components/bodies/LegislativeDistrictFinder.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/legislativeDistricts.ts`
- `web_docs/docs/development/council-districts.md`
- `web_docs/docs/development/legislative-districts.md`

## CI Status

See the PR checks on `d8f030a23d16`.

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
