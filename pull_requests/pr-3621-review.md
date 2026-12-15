---
pr: 3621
branch: feat/3417-llm-cost-list-billed-usd
title: "feat(dbt): expose api_key_name, api_key_tier, list_usd and billed_usd in llm cost models"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 2c3d06cec5e470c3784c7f5309afa622ee1ff0f6
verdict: approve
---

# PR Review: feat(dbt): expose api_key_name, api_key_tier, list_usd and billed_usd in llm cost models

## Summary

Automated review (#648) for PR #3621 on `feat/3417-llm-cost-list-billed-usd`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/_schema_llm_cost.yml`
- `dbt_project/models/marts/llm_call_cost.sql`
- `dbt_project/models/marts/llm_cost_daily.sql`
- `dbt_project/models/staging/llm_usage/_schema_stg_llm_usage.yml`
- `dbt_project/models/staging/llm_usage/stg_llm__call.sql`
- `dbt_project/tests/assert_llm_call_cost_free_tier_billed_zero.sql`

## CI Status

See the PR checks on `2c3d06cec5e4`.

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
