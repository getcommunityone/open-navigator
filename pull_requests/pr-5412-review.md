---
pr: 5412
branch: feat/2642-osm-footprint-satellite-view
title: "feat(data-centers): serve and draw OSM building footprints on site views"
author: jcbowyer
reviewed_at: 2026-12-26
reviewer: github-actions
head_sha: 15c86f54a0c620dc4655530bb0d6c2865ff04a2a
verdict: approve
---

# PR Review: feat(data-centers): serve and draw OSM building footprints on site views

## Summary

Automated review (#648) for PR #5412 on `feat/2642-osm-footprint-satellite-view`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/data_center_site_points.py`
- `tests/test_api_data_center_site_points.py`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/stance/SiteBuildingDialog.tsx`
- `web_app/src/components/stance/siteDetails.test.ts`
- `web_app/src/components/stance/siteDetails.ts`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/data-center-sites.md`

## CI Status

See the PR checks on `15c86f54a0c6`.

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
