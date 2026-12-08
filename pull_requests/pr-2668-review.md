---
pr: 2668
branch: feat/2663-site-card-details
title: "feat(data-centers): site card shows what its record knows, and the building outline"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: 3b5ea2c0544914e7e9c67b29740aede8ff2d2da0
verdict: approve
---

# PR Review: feat(data-centers): site card shows what its record knows, and the building outline

## Summary

Automated review (#648) for PR #2668 on `feat/2663-site-card-details`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/data_center_site_points.py`
- `dbt_project/contracts/data_center_site.odcs.yaml`
- `dbt_project/models/marts/_schema_data_center_site.yml`
- `dbt_project/models/marts/data_center_site.sql`
- `tests/test_api_data_center_site_points.py`
- `web_app/src/api/dataCenters.ts`
- `web_app/src/components/stance/SiteCard.test.tsx`
- `web_app/src/components/stance/SiteCard.tsx`
- `web_app/src/components/stance/SiteSatellite.tsx`
- `web_app/src/components/stance/siteDetails.test.ts`
- `web_app/src/components/stance/siteDetails.ts`
- `web_app/src/components/stance/siteMarkers.ts`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/data-center-sites.md`

## CI Status

See the PR checks on `3b5ea2c05449`.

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
