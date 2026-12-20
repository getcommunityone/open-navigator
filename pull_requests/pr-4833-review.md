---
pr: 4833
branch: feat/4756-loc-name-heading
title: "feat(places): Library of Congress name heading for each place (#4756)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: github-actions
head_sha: b028ee9f93072c9e7ac8ad6e7ada5390772a7c0c
verdict: approve
---

# PR Review: feat(places): Library of Congress name heading for each place (#4756)

## Summary

Automated review (#648) for PR #4833 on `feat/4756-loc-name-heading`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/place_loc_name.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_place_loc_name.yml`
- `dbt_project/models/marts/place_loc_name.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_loc__name_authority.sql`
- `dbt_project/models/staging/stg_wikidata__place_loc_id.sql`
- `packages/ingestion/src/ingestion/wikidata/place_loc_names.py`
- `packages/ingestion/tests/test_wikidata_place_loc_names_4756.py`
- `web_docs/docs/data-sources/citations.md`
- `web_docs/docs/data-sources/library-of-congress-place-names.md`

## CI Status

See the PR checks on `b028ee9f9307`.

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
