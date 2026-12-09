---
pr: 2684
branch: feat/2678-geocode-help-resources
title: "feat(ingestion): geocode help resources that have a street address but no coordinates"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 8ad3527bd5cc8ad4252e45ef02da69adbd04a1cf
verdict: approve
---

# PR Review: feat(ingestion): geocode help resources that have a street address but no coordinates

## Summary

Automated review (#648) for PR #2684 on `feat/2678-geocode-help-resources`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/homeless_resource.odcs.yaml`
- `dbt_project/models/marts/_schema_homeless_resource.yml`
- `dbt_project/models/marts/homeless_resource.sql`
- `dbt_project/models/staging/_staging.yml`
- `packages/ingestion/src/ingestion/geocode/backfill_homeless_resources.py`
- `packages/ingestion/tests/test_geocode_homeless_resources.py`
- `web_docs/docs/data-sources/homeless-resources.md`

## CI Status

See the PR checks on `8ad3527bd5cc`.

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
