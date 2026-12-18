---
pr: 4437
branch: feat/4220-public-safety-stations
title: "feat(map): fire and EMS and police stations on the map (#4220)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: c4bd9b727bbbb482d4eb979422d7230bb4484e66
verdict: approve
---

# PR Review: feat(map): fire and EMS and police stations on the map (#4220)

## Summary

Automated review (#648) for PR #4437 on `feat/4220-public-safety-stations`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/main.py`
- `api/routes/public_safety_station_points.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/public_safety_station.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_public_safety_station.yml`
- `dbt_project/models/marts/public_safety_station.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/usgs/_schema_stg_usgs.yml`
- `dbt_project/models/staging/usgs/stg_usgs__structure.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/ingestion/src/ingestion/usgs/__init__.py`
- `packages/ingestion/src/ingestion/usgs/structures.py`
- `packages/ingestion/tests/test_usgs_structures_4220.py`
- `tests/test_api_public_safety_stations_4220.py`
- `web_app/src/api/publicSafetyStations.ts`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/topicMapProps.tsx`
- `web_app/src/components/stance/LayerSwitch.tsx`
- `web_app/src/components/stance/PointLayer.tsx`
- `web_app/src/components/stance/StationClusterMap.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/components/stance/TopicCountyMap.tsx`
- `web_app/src/components/stance/mapLayer.ts`
- `web_app/src/components/stance/pointLayers.test.tsx`
- `web_app/src/components/stance/pointLayers.ts`
- `web_app/src/components/stance/stationColor.ts`
- `web_app/src/components/stance/stationsLayer.test.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/stationPopup.ts`
- `web_app/src/pages/TopicStory.tsx`
- `web_docs/docs/development/public-safety-stations-layer.md`

## CI Status

See the PR checks on `c4bd9b727bbb`.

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
