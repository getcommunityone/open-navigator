---
pr: 2322
branch: perf/2308-camera-server-clusters
title: "perf(deflock): cluster camera points on the server by viewport and zoom"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 88024caae0066e887a4abf3e84724a5766daff1d
verdict: approve
---

# PR Review: perf(deflock): cluster camera points on the server by viewport and zoom

## Summary

Automated review (#648) for PR #2322 on `perf/2308-camera-server-clusters`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/alpr_camera_points.py`
- `tests/test_api_alpr_camera_points.py`
- `web_app/src/api/alprCameras.ts`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/stance/CameraClusterMap.tsx`
- `web_app/src/components/stance/CameraLayerFrame.tsx`
- `web_app/src/components/stance/clusterMap.test.ts`
- `web_app/src/components/stance/clusterMapMath.ts`
- `web_docs/docs/data-sources/deflock-alpr-cameras.md`

## CI Status

See the PR checks on `88024caae006`.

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
