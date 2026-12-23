---
pr: 5140
branch: feat/2554-al-county-officials
title: "feat(dbt): serve Alabama's county officials from the Secretary of State's lookup"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: github-actions
head_sha: 8cc7bbffdd58fd6e256a93b913c515ca1b19610e
verdict: approve
---

# PR Review: feat(dbt): serve Alabama's county officials from the Secretary of State's lookup

## Summary

Automated review (#648) for PR #5140 on `feat/2554-al-county-officials`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/contact_official.odcs.yaml`
- `dbt_project/models/marts/_schema_contact_official.yml`
- `dbt_project/models/marts/contact_official.sql`
- `dbt_project/models/staging/_schema_stg_al_sos.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_al_sos__office.sql`
- `dbt_project/tests/assert_al_sos_offices_served.sql`
- `packages/ingestion/src/ingestion/sources/registry.yaml`
- `web_docs/docs/data-sources/alabama-sos-city-county-lookup.md`
- `web_docs/docs/data-sources/citations.md`

## CI Status

See the PR checks on `8cc7bbffdd58`.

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
