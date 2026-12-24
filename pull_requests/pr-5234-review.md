---
pr: 5234
branch: feat/5230-foundation-application-info
title: "feat(jobs): say how to apply to the foundations that fund job nonprofits (#5230)"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: 2800f09f95e9bbf8939cc060e41bd4b85bf70233
verdict: approve
---

# PR Review: feat(jobs): say how to apply to the foundations that fund job nonprofits (#5230)

## Summary

Automated review (#648) for PR #5234 on `feat/5230-foundation-application-info`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/funding_grants.py`
- `dbt_project/contracts/foundation_application_info.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/pf_application_text.sql`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_foundation_application_info.yml`
- `dbt_project/models/marts/foundation_application_info.sql`
- `dbt_project/models/staging/_schema_stg_givingtuesday.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_givingtuesday__pf_application.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/hosting/tests/test_serving_grants_keyword_2884.py`
- `packages/ingestion/src/ingestion/givingtuesday/pf_application.py`
- `packages/ingestion/tests/test_pf_application_5230.py`
- `tests/test_api_funding_funders_2838.py`
- `web_app/src/components/home/WorkforceFundersList.test.tsx`
- `web_app/src/components/home/WorkforceFundersList.tsx`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/data-sources/workforce-funders.md`

## CI Status

See the PR checks on `2800f09f95e9`.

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
