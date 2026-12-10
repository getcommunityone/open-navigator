---
pr: 2962
branch: feat/2954-camera-facing-cones
title: "feat(cameras): show which way a camera faces, a camera pin and a Street View card"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: 590d4e51558ca859ea124b4790a24f4781bc5aff
verdict: approve
---

# PR Review: feat(cameras): show which way a camera faces, a camera pin and a Street View card

## Summary

Automated review (#648) for PR #2962 on `feat/2954-camera-facing-cones`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/alpr_camera_points.py`
- `dbt_project/contracts/alpr_camera.odcs.yaml`
- `dbt_project/models/marts/_schema_alpr_camera.yml`
- `dbt_project/models/marts/alpr_camera.sql`
- `tests/test_api_alpr_camera_points.py`
- `web_app/src/api/alprCameras.ts`
- `web_app/src/components/stance/CameraClusterMap.tsx`
- `web_app/src/components/stance/CameraLayerFrame.tsx`
- `web_app/src/components/stance/cameraPin.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/cameraFacing.test.ts`
- `web_app/src/lib/cameraFacing.ts`
- `web_app/src/lib/cameraPopup.test.ts`
- `web_app/src/lib/cameraPopup.ts`
- `web_docs/docs/data-sources/deflock-alpr-cameras.md`

## CI Status

See the PR checks on `590d4e51558c`.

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
