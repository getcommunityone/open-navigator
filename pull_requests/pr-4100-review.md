---
pr: 4100
branch: feat/2110-ballot-location-bronze
title: "feat(ballot): land ballot-location checks in bronze and build ballot_measure_location"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: 80f3bd5f244b77e880ec61a22318bf2e983ff98e
verdict: approve
---

# PR Review: feat(ballot): land ballot-location checks in bronze and build ballot_measure_location

## Summary

Automated review (#648) for PR #4100 on `feat/2110-ballot-location-bronze`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/dbt_project.yml`
- `dbt_project/macros/ensure_ballot_location_tables.sql`
- `dbt_project/models/marts/_schema_ballot_measure_location.yml`
- `dbt_project/models/marts/ballot_measure_location.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_ballot_location__validation.sql`
- `packages/ingestion/src/ingestion/ballot_locations/load_bronze.py`
- `packages/ingestion/tests/test_ballot_location_load_bronze_2110.py`
- `web_docs/docs/development/ballot-measure-locations.md`

## CI Status

See the PR checks on `80f3bd5f244b`.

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
