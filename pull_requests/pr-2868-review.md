---
pr: 2868
branch: feat/2834-grants-gov-eligibility
title: "feat(ingestion): refresh Grants.gov opportunities with eligibility and funding categories"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 4790b29733d024d7488defb39d6119db78f735dd
verdict: approve
---

# PR Review: feat(ingestion): refresh Grants.gov opportunities with eligibility and funding categories

## Summary

Automated review (#648) for PR #2868 on `feat/2834-grants-gov-eligibility`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/grant_opportunity.odcs.yaml`
- `dbt_project/models/marts/_schema_grant_opportunity.yml`
- `dbt_project/models/marts/grant_opportunity.sql`
- `dbt_project/models/staging/_schema_stg_grants_gov.yml`
- `dbt_project/models/staging/stg_grants_gov__opportunity.sql`
- `dbt_project/seeds/_schema_grants_gov_eligibility.yml`
- `dbt_project/seeds/_schema_grants_gov_funding_category.yml`
- `dbt_project/seeds/grants_gov_eligibility.csv`
- `dbt_project/seeds/grants_gov_funding_category.csv`
- `packages/ingestion/src/ingestion/grants_gov/bronze.py`
- `packages/ingestion/src/ingestion/grants_gov/client.py`
- `packages/ingestion/tests/test_grants_gov_tagging.py`
- `web_docs/docs/data-sources/grants-gov-opportunities.md`

## CI Status

See the PR checks on `4790b29733d0`.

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
