---
pr: 2921
branch: feat/2873-special-district-filter
title: "feat(search): special districts filter by function on the Places page"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 6647a3f64cc3384c3b30f9ec2e00b1d922b8d0fe
verdict: approve
---

# PR Review: feat(search): special districts filter by function on the Places page

## Summary

Automated review (#648) for PR #2921 on `feat/2873-special-district-filter`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/search.py`
- `api/routes/search_postgres.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/special_districts.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_special_districts.yml`
- `tests/test_api_special_district_search_2873.py`
- `web_app/src/components/JurisdictionDiscovery.tsx`
- `web_app/src/pages/JurisdictionsSearch.tsx`
- `web_docs/docs/data-sources/census-government-units.md`

## CI Status

See the PR checks on `6647a3f64cc3`.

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
