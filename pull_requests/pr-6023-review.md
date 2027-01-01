---
pr: 6023
branch: claude/lucid-rubin-9wopzc
title: "feat(place): show why land-use requests get approved or denied"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: c3dcdad453e6f8057cee69eee79d78ea6b4e4bca
verdict: approve
---

# PR Review: feat(place): show why land-use requests get approved or denied

## Summary

Automated review (#648) for PR #6023 on `claude/lucid-rubin-9wopzc`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/routes/request_arguments.py`
- `dbt_project/contracts/land_use_request.odcs.yaml`
- `dbt_project/contracts/land_use_request_argument.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/dbt_project.yml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/intermediate/_schema_int_land_use_request.yml`
- `dbt_project/models/intermediate/int_land_use_request.sql`
- `dbt_project/models/marts/_schema_land_use_request.yml`
- `dbt_project/models/marts/land_use_request.sql`
- `dbt_project/models/marts/land_use_request_argument.sql`
- `dbt_project/seeds/_schema_request_argument.yml`
- `dbt_project/seeds/request_argument.csv`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `tests/test_api_request_arguments.py`
- `web_app/src/api/requestArguments.ts`
- `web_app/src/components/place/RequestArguments.test.tsx`
- `web_app/src/components/place/RequestArguments.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/town/TownSections.tsx`
- `web_docs/docs/development/data-contracts.md`
- `web_docs/docs/development/request-arguments.md`

## CI Status

See the PR checks on `c3dcdad453e6`.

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
