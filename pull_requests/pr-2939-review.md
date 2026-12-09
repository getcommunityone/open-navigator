---
pr: 2939
branch: feat/1074-990pf-foundation-grants
title: "feat(money): load 990-PF private foundation grants into grant with filing_form (#1074)"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: c1a40acf7ae052bdf33bb6c77b84b3d71152a95c
verdict: approve
---

# PR Review: feat(money): load 990-PF private foundation grants into grant with filing_form (#1074)

## Summary

Automated review (#648) for PR #2939 on `feat/1074-990pf-foundation-grants`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/grant.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/models/marts/_schema_grant.yml`
- `dbt_project/models/marts/grant.sql`
- `dbt_project/models/staging/_schema_stg_givingtuesday.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_grants_gt990pf__grants.sql`
- `packages/ingestion/src/ingestion/givingtuesday/load.py`
- `packages/ingestion/tests/test_givingtuesday_pf_grants.py`
- `web_docs/docs/development/company-funding.md`

## CI Status

See the PR checks on `c1a40acf7ae0`.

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
