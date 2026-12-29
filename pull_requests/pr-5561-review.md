---
pr: 5561
branch: feat/5560-home-address-tracts
title: "fix(privacy): keep a home's census block group and tract, not its address"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: cec33b7bbb8e5dce367e2ebe1e39821a2ddbc757
verdict: approve
---

# PR Review: fix(privacy): keep a home's census block group and tract, not its address

## Summary

Automated review (#648) for PR #5561 on `feat/5560-home-address-tracts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/meeting_place_tract.odcs.yaml`
- `dbt_project/macros/mask_home_places.sql`
- `dbt_project/models/marts/_schema_event_place_geocoded.yml`
- `dbt_project/models/marts/_schema_meeting_place_tract.yml`
- `dbt_project/models/marts/event_decision.sql`
- `dbt_project/models/marts/event_place.sql`
- `dbt_project/models/marts/event_place_geocoded.sql`
- `dbt_project/models/marts/meeting_place_tract.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_places__address.sql`
- `dbt_project/models/staging/stg_places__home_address.sql`
- `packages/ingestion/src/ingestion/geocode/home_tracts.py`
- `packages/ingestion/tests/test_home_address_tracts_5560.py`
- `packages/llm/src/llm/mentions/referenced/nightly.py`
- `packages/llm/src/llm/mentions/referenced/run.py`
- `packages/llm/tests/test_meeting_places_5463.py`
- `pull_requests/pr-5561-review.md`
- `web_docs/docs/development/meeting-mentions.md`

## CI Status

See the PR checks on `cec33b7bbb8e`.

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
