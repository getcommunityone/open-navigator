---
pr: 2075
branch: feat/2072-llm-cost-tables
title: "feat(dbt): cost per LLM call and per day as tables (llm_call_cost, llm_cost_daily)"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: 19c79d57a1de85b5b340649a970e2855f9d98af5
verdict: approve
---

# PR Review: feat(dbt): cost per LLM call and per day as tables (llm_call_cost, llm_cost_daily)

## Summary

Automated review (#648) for PR #2075 on `feat/2072-llm-cost-tables`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.claude/commands/nightly-crawl.md`
- `dbt_project/dbt_project.yml`
- `dbt_project/models/marts/_schema_llm_cost.yml`
- `dbt_project/models/marts/llm_call_cost.sql`
- `dbt_project/models/marts/llm_cost_daily.sql`
- `dbt_project/seeds/llm_model_price.csv`
- `dbt_project/seeds/llm_price_peak_window.csv`
- `dbt_project/seeds/schema.yml`
- `packages/llm/src/llm/usage/price_seed.py`
- `packages/llm/tests/test_price_seed.py`
- `packages/scrapers/scripts/youtube_run_priority_states_last_n.sh`
- `web_docs/docs/development/llm-usage-tracking.md`

## CI Status

See the PR checks on `19c79d57a1de`.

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
