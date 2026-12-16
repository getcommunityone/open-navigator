---
pr: 4094
branch: feat/4088-spend-paid-with
title: "feat(usage): show how each model cost was paid, and price every call that worked (#4088)"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: 0d4731ba245cebea7c0200106c29ac614618a126
verdict: approve
---

# PR Review: feat(usage): show how each model cost was paid, and price every call that worked (#4088)

## Summary

Automated review (#648) for PR #4094 on `feat/4088-spend-paid-with`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/batch_jobs.py`
- `dbt_project/dbt_project.yml`
- `dbt_project/models/marts/_schema_llm_cost.yml`
- `dbt_project/models/marts/llm_call_cost.sql`
- `dbt_project/models/marts/llm_cost_daily.sql`
- `dbt_project/seeds/llm_model_price.csv`
- `dbt_project/seeds/llm_payment_source.csv`
- `dbt_project/seeds/schema.yml`
- `dbt_project/tests/assert_llm_payment_source_no_overlap.sql`
- `packages/llm/src/llm/usage/calls.py`
- `packages/llm/src/llm/usage/price_seed.py`
- `packages/llm/src/llm/usage/prices.py`
- `packages/llm/src/llm/usage/prices.yaml`
- `packages/llm/tests/test_price_seed.py`
- `pull_requests/pr-4094-review.md`
- `tests/test_batch_job_spend_2073.py`
- `web_app/src/api/batchJobs.ts`
- `web_app/src/components/batch/SpendPanel.test.tsx`
- `web_app/src/components/batch/SpendPanel.tsx`
- `web_app/src/components/batch/spendLogic.ts`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/llm-usage-tracking.md`

## CI Status

See the PR checks on `0d4731ba245c`.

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
