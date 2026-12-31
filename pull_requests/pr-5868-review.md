---
pr: 5868
branch: feat/5847-parks-bikes-parking
title: "feat(places): parks, bike paths, parking and what our maps hold around a reader (#5847, #5848)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 25399c5f857cdb54fd0ff084ee60b4860aeea47c
verdict: approve
---

# PR Review: feat(places): parks, bike paths, parking and what our maps hold around a reader (#5847, #5848)

## Summary

Automated review (#648) for PR #5868 on `feat/5847-parks-bikes-parking`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/main.py`
- `api/routes/my_block.py`
- `api/routes/reels_near.py`
- `dbt_project/contracts/nearby_place.odcs.yaml`
- `dbt_project/contracts/outdoor_place.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/private_shelter_terms.sql`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/intermediate/_schema_int_map_point.yml`
- `dbt_project/models/intermediate/int_map_point.sql`
- `dbt_project/models/intermediate/int_map_point_area.sql`
- `dbt_project/models/marts/_schema_nearby_place.yml`
- `dbt_project/models/marts/_schema_outdoor_place.yml`
- `dbt_project/models/marts/census_tract_zip.sql`
- `dbt_project/models/marts/homeless_resource.sql`
- `dbt_project/models/marts/nearby_place.sql`
- `dbt_project/models/marts/outdoor_place.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/osm/_schema_stg_osm.yml`
- `dbt_project/models/staging/osm/stg_overture__outdoor_place.sql`
- `dbt_project/tests/nearby_place_matches_shelters.sql`
- `dbt_project/tests/nearby_place_private_locations.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/ingestion/src/ingestion/osm/outdoors.py`
- `packages/ingestion/tests/test_osm_outdoors_5847.py`
- `tests/test_api_my_block_5848.py`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/data-sources/citations.md`
- `web_docs/docs/data-sources/overture-maps.md`
- `web_docs/docs/development/my-block-around-you.md`

## CI Status

See the PR checks on `25399c5f857c`.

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
