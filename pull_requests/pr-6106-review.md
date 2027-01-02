---
pr: 6106
branch: feat/6098-zip-shape-map
title: "feat(near-home): the ZIP as named Census areas and blocks, on our own shapes (#6098)"
author: jcbowyer
reviewed_at: 2027-01-02
reviewer: github-actions
head_sha: 0165fe396f8d663f85d64bdfac599c1daabf20d0
verdict: approve
---

# PR Review: feat(near-home): the ZIP as named Census areas and blocks, on our own shapes (#6098)

## Summary

Automated review (#648) for PR #6106 on `feat/6098-zip-shape-map`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/near_home.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/zip_census_area.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/intermediate/int_census__block_street_name.sql`
- `dbt_project/models/intermediate/int_census__home_area.sql`
- `dbt_project/models/marts/_schema_zip_census_area.yml`
- `dbt_project/models/marts/zip_census_area.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `pull_requests/pr-6106-review.md`
- `tests/test_api_near_home_4216.py`
- `web_app/src/components/block/BlockPicker.test.tsx`
- `web_app/src/components/block/BlockPicker.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/NearHomePage.test.tsx`
- `web_app/src/pages/NearHomePage.tsx`
- `web_app/src/utils/censusBlocks.test.ts`
- `web_app/src/utils/censusBlocks.ts`
- `web_docs/docs/development/my-block-around-you.md`
- `web_docs/docs/development/privacy-and-data-ethics.md`

## CI Status

See the PR checks on `0165fe396f8d`.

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
