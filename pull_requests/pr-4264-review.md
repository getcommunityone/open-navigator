---
pr: 4264
branch: feat/2927-zip-block-population
title: "feat(lookup): open the right town from a ZIP, with a question only when the ZIP is split"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 193b806fcb401f139e2e3d6d72b66b4287179d8d
verdict: approve
---

# PR Review: feat(lookup): open the right town from a ZIP, with a question only when the ZIP is split

## Summary

Automated review (#648) for PR #4264 on `feat/2927-zip-block-population`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/place_scope.py`
- `api/routes/favorite_places.py`
- `api/routes/zip_lookup.py`
- `api/telemetry.py`
- `api/zip_lookup.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/zip_jurisdiction_overlap.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_zip_jurisdiction_overlap.yml`
- `dbt_project/models/marts/zip_jurisdiction_overlap.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_census__block_2020.sql`
- `packages/core-lib/src/core_lib/redact.py`
- `packages/core-lib/tests/test_redact.py`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/ingestion/src/ingestion/census/zcta_blocks.py`
- `packages/ingestion/tests/test_census_zcta_blocks_2927.py`
- `tests/test_api_zip_lookup_route_2927.py`
- `tests/test_favorite_places_routes.py`
- `tests/test_unsubscribe_routes.py`
- `tests/test_zip_lookup.py`
- `web_app/src/components/AddressLookup.tsx`
- `web_app/src/components/ZipSplitQuestions.test.tsx`
- `web_app/src/components/home/FindMyTown.tsx`
- `web_app/src/components/home/HomeHero.tsx`
- `web_app/src/components/home/HomeYourTown.tsx`
- `web_app/src/contexts/LocationContext.tsx`
- `web_app/src/contexts/savedPlace.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/town/YourTown.tsx`
- `web_app/src/utils/findMyTown.test.ts`
- `web_app/src/utils/findMyTown.ts`
- `web_app/src/utils/zipLookup.ts`
- `web_docs/docs/development/zip-lookup-by-boundary.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `193b806fcb40`.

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
