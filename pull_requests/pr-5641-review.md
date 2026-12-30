---
pr: 5641
branch: fix/5638-map-steps-to-streets
title: "fix(maps): pins maps come closer step by step, streets last, and the list follows the area"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: 52e7b2c05c365e572384f0cd60edf31d0c49b2df
verdict: approve
---

# PR Review: fix(maps): pins maps come closer step by step, streets last, and the list follows the area

## Summary

Automated review (#648) for PR #5641 on `fix/5638-map-steps-to-streets`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/main.py`
- `api/routes/places_map_counties.py`
- `tests/test_api_places_map_counties.py`
- `web_app/src/api/placesMap.ts`
- `web_app/src/components/explorer/PlacesMapView.test.tsx`
- `web_app/src/components/explorer/PlacesMapView.tsx`
- `web_app/src/components/explorer/PlacesPinsMap.test.tsx`
- `web_app/src/components/explorer/PlacesPinsMap.tsx`
- `web_app/src/components/explorer/SiteList.tsx`
- `web_app/src/components/explorer/placesZoom.test.ts`
- `web_app/src/components/explorer/placesZoom.ts`
- `web_app/src/components/home/useFlyingFrame.ts`
- `web_app/src/components/stance/PointLayer.tsx`
- `web_app/src/components/stance/SiteMarks.tsx`
- `web_app/src/components/stance/pointLayers.ts`
- `web_app/src/index.css`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/dotMatrix.ts`
- `web_docs/docs/guides/data-explorer-matrix-map.md`

## CI Status

See the PR checks on `52e7b2c05c36`.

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
