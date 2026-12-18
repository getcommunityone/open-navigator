---
pr: 4525
branch: feat/4221-schools-tab
title: "feat(places): a Schools tab, and older recordings instead of a wrong \"none\""
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: df9b733908d3502437a8100036f644ad39f65272
verdict: approve
---

# PR Review: feat(places): a Schools tab, and older recordings instead of a wrong "none"

## Summary

Automated review (#648) for PR #4525 on `feat/4221-schools-tab`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/routes/place_schools.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/public_school.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_public_school.yml`
- `dbt_project/models/marts/public_school.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `tests/test_api_place_schools_4221.py`
- `web_app/src/App.tsx`
- `web_app/src/api/placeSchools.ts`
- `web_app/src/components/place/PastRecordings.tsx`
- `web_app/src/hooks/usePlaceSchools.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/town/TownFrontPage.tsx`
- `web_app/src/pages/town/TownLayout.tsx`
- `web_app/src/pages/town/TownSchools.tsx`
- `web_app/src/pages/town/TownSections.tsx`
- `web_app/src/pages/town/town.test.tsx`
- `web_app/src/utils/townPaths.ts`
- `web_docs/docs/development/public-schools.md`
- `web_docs/docs/development/site-map.md`
- `web_docs/docs/development/your-town-pages.md`

## CI Status

See the PR checks on `df9b733908d3`.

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
