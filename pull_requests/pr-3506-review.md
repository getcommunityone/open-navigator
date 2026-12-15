---
pr: 3506
branch: feat/3482-site-addresses
title: "feat(data-centers): each site with a point and no address shows the nearest street, as \"Near ...\""
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: github-actions
head_sha: ea5084701aa10c58f11dcb4609efe657d2a1029c
verdict: approve
---

# PR Review: feat(data-centers): each site with a point and no address shows the nearest street, as "Near ..."

## Summary

Automated review (#648) for PR #3506 on `feat/3482-site-addresses`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/data_center_site_points.py`
- `dbt_project/contracts/data_center_site.odcs.yaml`
- `dbt_project/models/marts/_schema_data_center_site.yml`
- `dbt_project/models/marts/data_center_site.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/data_centers/_schema_stg_data_centers.yml`
- `dbt_project/models/staging/data_centers/stg_data_center_site_address.sql`
- `packages/ingestion/src/ingestion/data_centers/site_address.py`
- `packages/ingestion/tests/test_data_center_site_address.py`
- `tests/test_api_data_center_site_points.py`
- `web_app/src/components/stance/SiteBuildingDialog.tsx`
- `web_app/src/components/stance/SiteCard.test.tsx`
- `web_app/src/components/stance/SiteCard.tsx`
- `web_app/src/components/stance/SiteStreetMap.tsx`
- `web_app/src/components/stance/clusterMapMath.ts`
- `web_app/src/components/stance/siteDetails.test.ts`
- `web_app/src/components/stance/siteDetails.ts`
- `web_app/src/components/stance/siteMarkers.ts`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/data-sources/citations.md`
- `web_docs/docs/development/data-center-sites.md`

## CI Status

See the PR checks on `ea5084701aa1`.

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
