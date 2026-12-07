---
pr: 2291
branch: feat/2279-site-street-map
title: "feat(stories): data center sites drill down in place on a street map; round pins and zoom limits on story maps"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 1df3dc56701f7b5989eff7eb14a638c4096f5006
verdict: approve
---

# PR Review: feat(stories): data center sites drill down in place on a street map; round pins and zoom limits on story maps

## Summary

Automated review (#648) for PR #2291 on `feat/2279-site-street-map`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/data_center_site_points.py`
- `pull_requests/pr-2291-review.md`
- `tests/test_api_data_center_site_points.py`
- `web_app/src/components/stance/CameraClusterMap.tsx`
- `web_app/src/components/stance/CameraLayerFrame.tsx`
- `web_app/src/components/stance/SiteLayerFrame.tsx`
- `web_app/src/components/stance/SiteStreetMap.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/clusterMap.test.ts`
- `web_app/src/components/stance/clusterMap.tsx`
- `web_app/src/components/stance/clusterMapMath.ts`
- `web_app/src/components/stance/siteMarkers.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/styles/folio.css`
- `web_app/src/types/leaflet.markercluster.d.ts`
- `web_docs/docs/data-sources/deflock-alpr-cameras.md`
- `web_docs/docs/development/data-center-meeting-lean.md`

## CI Status

See the PR checks on `1df3dc56701f`.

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
