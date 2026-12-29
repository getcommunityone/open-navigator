---
pr: 5412
branch: feat/2642-osm-footprint-satellite-view
title: "feat(data-centers): serve and draw OSM building footprints on site views"
author: owner
reviewed_at: 2026-12-26
reviewer: antigravity
verdict: approve-with-nits
---

# PR Review: feat(data-centers): serve and draw OSM building footprints on site views

## Summary
Completes the final slice of `#2642` (loader `#3883`, dbt mart `public.data_center_site_footprint` `#5145`): serves OpenStreetMap building footprints as the fallback outline when USA Structures (`data_center_site_structure`) has no match, includes `data_center_site_footprint` in `has_structure`, and draws/credits them (`© OpenStreetMap contributors`, ODbL) on the site's satellite and street views. Regenerates `web_app/src/lib/api.types.ts` (`+2/-2`) and updates `web_docs/docs/development/data-center-sites.md`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
1. Live browser visual check on a matched OSM-only site was not run locally; API fallback, credit selection, and Leaflet attribution prop are covered by unit tests and `tsc --noEmit`.
2. In `HomeShapeMap.tsx`, `STREET_OUTLINES_CREDIT` names both USA Structures and OpenStreetMap when any street outline is drawn; tracking per-source counts could trim the unused credit if desired later.

## Verification
- `pytest -q tests/test_api_data_center_site_points.py`: `10 passed`.
- `ruff check api/routes/data_center_site_points.py tests/test_api_data_center_site_points.py`: `All checks passed!`.
- `export_openapi.py` + `openapi-typescript`: `367 paths`, `api.types.ts` `4 +-`.
- `npx tsc --noEmit` (Node 24): exit 0.
- `npx vitest run src/components/stance/siteDetails.test.ts src/components/stance/buildingFactLines.test.ts src/components/stance/siteStreet.test.ts`: 3 passed, 22 tests passed.
- GitHub Actions checks pending at review commit time.

## Scans
- Secrets: clean.
- Privacy / personal data: clean (public data center building outlines only; no personal data).
- Licensing / attribution: ODbL credit `"© OpenStreetMap contributors"` shown both in `SiteBuildingDialog` (`data-outline-credit` and Leaflet attribution) and in `HomeShapeMap` (`STREET_OUTLINES_CREDIT`).
- Fabricated data / nonprofit neutrality: clean.

## Verdict
approve-with-nits.
