---
pr: 5083
branch: feat/4496-nickname-aliases
title: "feat(places): nicknames from Wikidata's also-known-as names, the most mentioned first"
author: jcbowyer
reviewed_at: 2026-12-22
reviewer: github-actions
head_sha: d66967260e43e6c0265ef401ef3480cdc904cbb5
verdict: approve
---

# PR Review: feat(places): nicknames from Wikidata's also-known-as names, the most mentioned first

## Summary

Automated review (#648) for PR #5083 on `feat/4496-nickname-aliases`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/place_nickname.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/models/intermediate/_schema_int_place_nickname.yml`
- `dbt_project/models/intermediate/int_place_nickname__candidate.sql`
- `dbt_project/models/marts/_schema_place_nickname.yml`
- `dbt_project/models/marts/_schema_place_nickname_mention.yml`
- `dbt_project/models/marts/place_nickname.sql`
- `dbt_project/models/marts/place_nickname_mention.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_wikidata__place_nickname.sql`
- `packages/ingestion/src/ingestion/wikidata/place_nicknames.py`
- `packages/ingestion/tests/test_wikidata_place_nicknames_4212.py`
- `web_docs/docs/data-sources/citations.md`
- `web_docs/docs/data-sources/wikidata-place-nicknames.md`
- `web_docs/docs/development/site-map.md`

## CI Status

See the PR checks on `d66967260e43`.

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
