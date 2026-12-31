---
pr: 5846
branch: feat/5841-reels-near-levels
title: "feat(reels): clips by block, neighborhood, ZIP or town (#5841)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: e84f3fdf0c5a45bc037ad9d4a1315b1107e5da90
verdict: approve
---

# PR Review: feat(reels): clips by block, neighborhood, ZIP or town (#5841)

## Summary

Automated review (#648) for PR #5846 on `feat/5841-reels-near-levels`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/main.py`
- `api/routes/reels.py`
- `api/routes/reels_near.py`
- `dbt_project/contracts/census_tract_zip.odcs.yaml`
- `dbt_project/contracts/reel_area.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/macros/reel_area_key.sql`
- `dbt_project/models/marts/_schema_reel_area.yml`
- `dbt_project/models/marts/census_tract_zip.sql`
- `dbt_project/models/marts/reel_area.sql`
- `dbt_project/tests/reel_area_homes.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/hosting/src/hosting/topic_nightly.py`
- `tests/test_api_reels_near_5841.py`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/reels-design.md`

## CI Status

See the PR checks on `e84f3fdf0c5a`.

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
