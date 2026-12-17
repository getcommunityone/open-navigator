---
pr: 4322
branch: feat/4216-follow-neighborhood
title: "feat(near-home): follow my neighborhood by its Census block group"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 4630db1116aa6b8dfaba669a225312e9e07fc0fc
verdict: approve
---

# PR Review: feat(near-home): follow my neighborhood by its Census block group

## Summary

Automated review (#648) for PR #4322 on `feat/4216-follow-neighborhood`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `Makefile`
- `api/data_version.py`
- `api/main.py`
- `api/models.py`
- `api/routes/my_neighborhood.py`
- `api/routes/near_home.py`
- `dbt_project/contracts/census_block_group.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_census_block_group.yml`
- `dbt_project/models/marts/census_block_group.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/tests/assert_census_block_group_is_governed.sql`
- `packages/hosting/scripts/neon/migrations/119_revoke_public_reader_runtime_tables.sql`
- `packages/hosting/scripts/neon/migrations/134_user_neighborhood.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/ingestion/src/ingestion/census/block_groups.py`
- `packages/ingestion/tests/test_census_block_groups_4216.py`
- `pull_requests/pr-4322-review.md`
- `tests/db/test_user_neighborhood_db_4216.py`
- `tests/test_api_my_neighborhood_4216.py`
- `tests/test_response_cache_allowlist_3540.py`
- `web_app/src/components/NeighborhoodFollow.test.tsx`
- `web_app/src/components/NeighborhoodFollow.tsx`
- `web_app/src/lib/analytics.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/follows.ts`
- `web_app/src/lib/myNeighborhood.ts`
- `web_app/src/pages/NearHomePage.tsx`
- `web_app/src/utils/nearHome.ts`
- `web_docs/docs/data-sources/census-shapefiles.md`
- `web_docs/docs/development/privacy-and-data-ethics.md`
- `web_docs/docs/development/site-map.md`
- `web_docs/docs/development/weekly-email-and-alerts-design.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `4630db1116aa`.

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
