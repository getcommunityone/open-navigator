---
pr: 4401
branch: feat/4212-place-nicknames
title: "feat(places): a town's approved Wikidata nickname, \"Around [nickname]\" under its name (#4212)"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: d576a76e89017af541742704b3553ce5e4fa1145
verdict: approve
---

# PR Review: feat(places): a town's approved Wikidata nickname, "Around [nickname]" under its name (#4212)

## Summary

Automated review (#648) for PR #4401 on `feat/4212-place-nicknames`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/places.py`
- `dbt_project/contracts/place_nickname.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/dbt_project.yml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_place_nickname.yml`
- `dbt_project/models/marts/place_nickname.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_wikidata__place_nickname.sql`
- `dbt_project/seeds/_schema_place_nickname_approval.yml`
- `dbt_project/seeds/place_nickname_approval.csv`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/ingestion/src/ingestion/sources/registry.yaml`
- `packages/ingestion/src/ingestion/wikidata/place_nicknames.py`
- `packages/ingestion/tests/test_wikidata_place_nicknames_4212.py`
- `tests/test_api_places_4204.py`
- `web_app/src/components/PlacePhotoHeader.css`
- `web_app/src/components/place/PlaceNickname.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/town/TownLayout.tsx`
- `web_app/src/pages/town/town.test.tsx`
- `web_docs/docs/data-sources/citations.md`
- `web_docs/docs/data-sources/wikidata-place-nicknames.md`
- `web_docs/docs/development/site-map.md`
- `web_docs/docs/development/your-town-pages.md`

## CI Status

See the PR checks on `d576a76e8901`.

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
