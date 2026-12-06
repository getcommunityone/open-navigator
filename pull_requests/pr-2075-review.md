---
pr: 2075
branch: feat/2072-llm-cost-tables
title: "feat(dbt): cost per LLM call and per day as tables (llm_call_cost, llm_cost_daily)"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: claude (coordinator review of a subagent-built change); supersedes the automated #648 pass
head_sha: 19c79d57
verdict: approve-with-nits
---

# PR Review: cost per LLM call and per day as tables

## Summary
- Price seeds are generated from `prices.yaml` by `python -m llm.usage.price_seed`, with a drift test.
- `gold.llm_call_cost` (per call) and `gold.llm_cost_daily` (per day × provider × model × mode × stage) have
  enforced contracts and PKs. They stay out of public.
- `llm.usage.load_bronze` runs after the batch analyze/reports steps.
- Docs are in `llm-usage-tracking.md`. CI is green.

## Verification
- The SQL follows `llm.usage.prices.call_cost_usd`: longest key prefix first, then mode, `valid_until`, the
  peak/off-peak window, and the cached rate only when cached tokens are present. Costs are null rather than
  guessed.
- 23 tests pass, including a Python twin of the SQL checked against `call_cost_usd` on about 21 fixtures.
- Live check: all 174,316 calls agree with `call_cost_usd` on null vs non-null and are within $0.000001. Daily totals
  match `llm.usage.report`; the only gap is $0.0002 of rounding on one day.
- It found the Dec 6 Jev full read ($17.33, within its $25 cap; confirmed with session 3c).

## Scans
Secrets: clean. Fabricated data: none; unpriced calls stay null. Personal data: none. Destructive changes: none;
these are new tables.

## Findings
### 🔵 Nits
- There's no FK to `stg_llm__call`, because it's a view. The reason is documented.
- An unsourced price entry would fall back to a shorter prefix in SQL while Python returns None. No current entry is
  affected; worth a guard test later.
- `stg_llm__call` must be rebuilt after a bronze load if it was first built empty. This is covered in the runbook
  note.

## Verdict
**approve-with-nits.**
