---
pr: 2397
branch: feat/2288-womenshelters
title: "feat(shelters): load womenshelters.org listings into bronze and homeless_resource"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: b1971b74a3fd2a610f91fceff85a31ced2825baa
verdict: approve
---

# PR Review: feat(shelters): load womenshelters.org listings into bronze and homeless_resource

## Summary

Automated review (#648) for PR #2397 on `feat/2288-womenshelters`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/homeless_resource.odcs.yaml`
- `dbt_project/models/marts/_schema_homeless_resource.yml`
- `dbt_project/models/marts/homeless_resource.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/shelters/_schema_stg_shelters.yml`
- `dbt_project/models/staging/shelters/stg_womenshelters__listing.sql`
- `packages/ingestion/src/ingestion/shelters/womenshelters.py`
- `packages/ingestion/tests/test_shelters_womenshelters.py`
- `web_docs/docs/data-sources/homeless-resources.md`

## CI Status

See the PR checks on `b1971b74a3fd`.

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
