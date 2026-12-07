---
pr: 2329
branch: feat/2309-feedam-hsds
title: "feat(shelters): add Feed America's open HSDS food directory to homeless_resource"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 1837e4d5ef66ae8ba6163198311813291cfddecf
verdict: approve
---

# PR Review: feat(shelters): add Feed America's open HSDS food directory to homeless_resource

## Summary

Automated review (#648) for PR #2329 on `feat/2309-feedam-hsds`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/_schema_homeless_resource.yml`
- `dbt_project/models/marts/homeless_resource.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/shelters/_schema_stg_shelters.yml`
- `dbt_project/models/staging/shelters/stg_hsds__service_location.sql`
- `packages/ingestion/src/ingestion/shelters/hsds.py`
- `packages/ingestion/tests/test_shelters_hsds.py`
- `web_docs/docs/data-sources/homeless-resources.md`

## CI Status

See the PR checks on `1837e4d5ef66`.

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
