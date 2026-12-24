---
pr: 5242
branch: feat/2836-business-programs
title: "feat(jobs): list the government programs that help businesses (#2836)"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: 8b1ed772508fc49e5130cd8f27983fe121e28f58
verdict: approve
---

# PR Review: feat(jobs): list the government programs that help businesses (#2836)

## Summary

Automated review (#648) for PR #5242 on `feat/2836-business-programs`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/funding_grants.py`
- `dbt_project/contracts/business_program.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_business_program.yml`
- `dbt_project/models/marts/business_program.sql`
- `dbt_project/models/staging/_staging.yml`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/ingestion/src/ingestion/business_programs/__init__.py`
- `packages/ingestion/src/ingestion/business_programs/load.py`
- `packages/ingestion/tests/test_business_programs_2836.py`
- `tests/test_api_funding_business_programs_2836.py`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/data-sources/business-programs.md`
- `web_docs/docs/data-sources/citations.md`

## CI Status

See the PR checks on `8b1ed772508f`.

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
