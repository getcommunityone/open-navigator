---
pr: 3503
branch: feat/3492-camera-counties
title: "feat(cameras): a state's camera map opens on county counts, and one click on a county reaches street view"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: github-actions
head_sha: 532186c72a6b01d307a496664abfb2989d2c5bb8
verdict: approve
---

# PR Review: feat(cameras): a state's camera map opens on county counts, and one click on a county reaches street view

## Summary

Automated review (#648) for PR #3503 on `feat/3492-camera-counties`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/alpr_camera_points.py`
- `tests/test_api_alpr_camera_points.py`
- `web_app/src/api/alprCameras.ts`
- `web_app/src/components/stance/CameraClusterMap.tsx`
- `web_app/src/components/stance/CameraLayerFrame.tsx`
- `web_app/src/components/stance/cameraDrill.test.ts`
- `web_app/src/components/stance/cameraDrill.ts`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/data-sources/deflock-alpr-cameras.md`

## CI Status

See the PR checks on `532186c72a6b`.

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
