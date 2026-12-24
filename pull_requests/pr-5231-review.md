---
pr: 5231
branch: feat/2838-jobs-funders
title: "feat(jobs): list who funds job and workforce nonprofits in each state (#2838)"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: 91b8e0e13695adf15d71ad0a2801b860f05b6089
verdict: approve
---

# PR Review: feat(jobs): list who funds job and workforce nonprofits in each state (#2838)

## Summary

Automated review (#648) for PR #5231 on `feat/2838-jobs-funders`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/funding_grants.py`
- `dbt_project/contracts/funder_topic_state.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_funder_topic_state.yml`
- `dbt_project/models/marts/funder_topic_state.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/hosting/tests/test_serving_grants_keyword_2884.py`
- `tests/test_api_funding_funders_2838.py`
- `web_app/src/api/fundingGrants.ts`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeWorkforceFunders.tsx`
- `web_app/src/components/home/WorkforceFundersList.test.tsx`
- `web_app/src/components/home/WorkforceFundersList.tsx`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/data-sources/workforce-funders.md`

## CI Status

See the PR checks on `91b8e0e13695`.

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
