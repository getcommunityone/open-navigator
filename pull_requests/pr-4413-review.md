---
pr: 4413
branch: feat/4218-council-district-lookup
title: "feat(places): which council district am I in, from the city's own map, on the Government tab"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 7c9dc04a63d53cc0d7f219d20e273ba8e56360a5
verdict: approve
---

# PR Review: feat(places): which council district am I in, from the city's own map, on the Government tab

## Summary

Automated review (#648) for PR #4413 on `feat/4218-council-district-lookup`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/routes/council_districts.py`
- `dbt_project/contracts/council_district.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_council_district.yml`
- `dbt_project/models/marts/council_district.sql`
- `dbt_project/models/staging/law/_schema_stg_law.yml`
- `dbt_project/models/staging/law/stg_law_area_boundary.sql`
- `dbt_project/seeds/_schema_place_law_area_rule.yml`
- `dbt_project/seeds/law_area_boundary_layer.csv`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `pull_requests/pr-4413-review.md`
- `tests/test_api_council_districts_4218.py`
- `web_app/src/components/bodies/CouncilDistrictFinder.test.tsx`
- `web_app/src/components/bodies/CouncilDistrictFinder.tsx`
- `web_app/src/components/bodies/CouncilDistrictMap.css`
- `web_app/src/components/bodies/CouncilDistrictMap.tsx`
- `web_app/src/components/bodies/PlaceGovernance.tsx`
- `web_app/src/components/bodies/councilDistrictColors.ts`
- `web_app/src/lib/councilDistricts.test.ts`
- `web_app/src/lib/councilDistricts.ts`
- `web_docs/docs/development/council-districts.md`

## CI Status

See the PR checks on `7c9dc04a63d5`.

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
