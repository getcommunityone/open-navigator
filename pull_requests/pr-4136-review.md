---
pr: 4136
branch: feat/3978-venues-data-and-map
title: "feat(entertainment): load venues and parks and draw every locations layer on the shape map"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: b7b766d999e9796183edaa881ad947005af914b9
verdict: approve-with-nits
---

# PR Review: feat(entertainment): load venues and parks and draw every locations layer on the shape map

## Summary

Automated review (#648) for PR #4136 on `feat/3978-venues-data-and-map`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/cache_admin.py`
- `api/routes/entertainment_locations.py`
- `dbt_project/contracts/entertainment_location.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_entertainment_location.yml`
- `dbt_project/models/marts/entertainment_location.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/osm/_schema_stg_osm.yml`
- `dbt_project/models/staging/osm/stg_osm__entertainment_location.sql`
- `packages/ingestion/src/ingestion/osm/entertainment_locations.py`
- `packages/ingestion/src/ingestion/osm/layercake.py`
- `packages/ingestion/tests/test_osm_layercake_3978.py`
- `tests/test_api_entertainment_locations_3978.py`
- `web_app/src/api/entertainmentLocations.ts`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/stance/CameraClusterMap.tsx`
- `web_app/src/components/stance/CrashClusterMap.tsx`
- `web_app/src/components/stance/CrashLayerFrame.tsx`
- `web_app/src/components/stance/HealthClusterMap.tsx`
- `web_app/src/components/stance/HealthLayerFrame.tsx`
- `web_app/src/components/stance/PointLayer.tsx`
- `web_app/src/components/stance/SiteMarks.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/VenueClusterMap.tsx`
- `web_app/src/components/stance/VenueLayerFrame.tsx`
- `web_app/src/components/stance/areaBasemap.test.tsx`
- `web_app/src/components/stance/clusterMap.tsx`
- `web_app/src/components/stance/countyMapWords.ts`
- `web_app/src/components/stance/crashLayer.test.tsx`
- `web_app/src/components/stance/healthLayer.test.tsx`
- `web_app/src/components/stance/pointLayers.test.tsx`
- `web_app/src/components/stance/pointLayers.ts`
- `web_app/src/components/stance/siteMarkers.ts`
- `web_app/src/components/stance/venueColor.ts`
- `web_app/src/components/stance/venueLayer.test.tsx`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/data-sources/citations.md`
- `web_docs/docs/data-sources/deflock-alpr-cameras.md`
- …and 2 more

## CI Status

See the PR checks on `b7b766d999e9`.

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

**approve-with-nits**
