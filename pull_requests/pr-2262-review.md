---
pr: 2262
branch: feat/2229-alpr-camera-places
title: "feat(deflock): place ALPR cameras in their county and city, with a clustered camera layer on the map"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: b720b6d950754d06917977ddbfb159c498344810
verdict: approve
---

# PR Review: feat(deflock): place ALPR cameras in their county and city, with a clustered camera layer on the map

## Summary

Automated review (#648) for PR #2262 on `feat/2229-alpr-camera-places`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/main.py`
- `api/routes/alpr_camera_points.py`
- `dbt_project/contracts/alpr_camera.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_alpr_camera.yml`
- `dbt_project/models/marts/alpr_camera.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/census_boundary/_schema_stg_census_boundary.yml`
- `dbt_project/models/staging/census_boundary/stg_census_boundary.sql`
- `packages/ingestion/pyproject.toml`
- `packages/ingestion/src/ingestion/census/boundaries.py`
- `requirements.txt`
- `tests/test_api_alpr_camera_points.py`
- `web_app/src/api/alprCameras.ts`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/stance/CameraClusterMap.tsx`
- `web_app/src/components/stance/CameraLayerFrame.tsx`
- `web_app/src/components/stance/LayerSwitch.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/TopicCountyMap.tsx`
- `web_app/src/components/stance/cameraColor.ts`
- `web_app/src/components/stance/mapLayer.test.ts`
- `web_app/src/components/stance/mapLayer.ts`
- `web_app/src/lib/cameraPopup.test.ts`
- `web_app/src/lib/cameraPopup.ts`
- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/types/leaflet.markercluster.d.ts`
- `web_docs/docs/data-sources/deflock-alpr-cameras.md`

## CI Status

See the PR checks on `b720b6d95075`.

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
