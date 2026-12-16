---
pr: 4083
branch: feat/4022-deadly-crashes-layer
title: "feat(map): deadly crash locations on the Traffic safety map"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: 2ffc11f4dce5fa95bd500ac6507b2c2e4398ce63
verdict: approve
---

# PR Review: feat(map): deadly crash locations on the Traffic safety map

## Summary

Automated review (#648) for PR #4083 on `feat/4022-deadly-crashes-layer`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/main.py`
- `api/routes/cache_admin.py`
- `api/routes/deadly_crash_points.py`
- `dbt_project/contracts/fatal_crash.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_fatal_crash.yml`
- `dbt_project/models/marts/fatal_crash.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/fars/_schema_stg_fars.yml`
- `dbt_project/models/staging/fars/stg_fars__accident.sql`
- `dbt_project/tests/assert_fatal_crash_point_in_its_state.sql`
- `pull_requests/pr-4083-review.md`
- `tests/test_api_deadly_crash_points.py`
- `web_app/src/api/deadlyCrashes.ts`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/topicMapProps.tsx`
- `web_app/src/components/stance/CrashClusterMap.tsx`
- `web_app/src/components/stance/CrashLayerFrame.tsx`
- `web_app/src/components/stance/LayerSwitch.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/components/stance/TopicCountyMap.tsx`
- `web_app/src/components/stance/clusterMap.test.ts`
- `web_app/src/components/stance/clusterMapMath.ts`
- `web_app/src/components/stance/crashColor.ts`
- `web_app/src/components/stance/crashLayer.test.tsx`
- `web_app/src/components/stance/mapLayer.ts`
- `web_app/src/components/stance/useCrashStates.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/deadlyCrashPopup.ts`
- `web_app/src/pages/TopicStory.tsx`
- `web_docs/docs/data-sources/citations.md`
- `web_docs/docs/development/deadly-crashes-layer.md`
- `web_docs/docs/development/fatal-crash-layer.md`

## CI Status

See the PR checks on `2ffc11f4dce5`.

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
