---
pr: 5582
branch: feat/5580-reels-census-block-mapping
title: "Map mentioned meeting places and Reels to 2020 Census blocks (#5580)"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: 92a14e769b18da014a55c1b52065f0babc7c72d4
verdict: approve
---

# PR Review: Map mentioned meeting places and Reels to 2020 Census blocks (#5580)

## Summary

Automated review (#648) for PR #5582 on `feat/5580-reels-census-block-mapping`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/reels.py`
- `dbt_project/contracts/meeting_place_tract.odcs.yaml`
- `dbt_project/models/marts/_schema_meeting_place_tract.yml`
- `dbt_project/models/marts/meeting_place_tract.sql`
- `dbt_project/models/staging/_staging.yml`
- `packages/ingestion/src/ingestion/geocode/__init__.py`
- `packages/ingestion/src/ingestion/geocode/backfill_places.py`
- `packages/ingestion/src/ingestion/geocode/census_batch.py`
- `packages/ingestion/tests/test_geocode_backfill_targets.py`
- `packages/ingestion/tests/test_geocode_census_batch.py`
- `tests/test_api_reels_5432.py`
- `web_app/src/api/reels.ts`

## CI Status

See the PR checks on `92a14e769b18`.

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
