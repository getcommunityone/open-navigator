---
sidebar_position: 31
title: LLM spending budget
description: The daily, per-step and monthly per-model limits every paid model call must fit, and how to read month-to-date spend.
---

# LLM spending budget

The nightly crawl spent about $20 a night unattended, with no limit and no alert ([#3031](https://github.com/getcommunityone/open-navigator/issues/3031)). The budget guard decides whether a paid model call may go out. The code is `packages/llm/src/llm/usage/budget.py`. How calls are recorded is in [LLM and GPU usage tracking](./llm-usage-tracking.md).

## The limits

A paid call goes out only if it fits every limit that applies.

| Limit | Env | Default |
|---|---|---|
| Daily, all steps | `LLM_DAILY_BUDGET_USD` | **0**: no paid model is called |
| Daily, one step (replaces the daily limit for that step) | `LLM_BUDGET_USD_<STEP>`, for example `LLM_BUDGET_USD_ANALYZE_LIGHT` | not set |
| Monthly, all models | `LLM_MONTHLY_BUDGET_USD` | 200 |
| Monthly, one model | `LLM_MONTHLY_BUDGET_USD_<MODEL>`, for example `LLM_MONTHLY_BUDGET_USD_CLAUDE_HAIKU_5_5` | the owner's split below |

The owner's monthly split (2026-12-10, D9 and D10 on #3031):

| Budget line | Env suffix | Monthly limit |
|---|---|---|
| `gemini-3.1-flash-lite` | `GEMINI_3_1_FLASH_LITE` | $100 |
| `claude-haiku-5-5` | `CLAUDE_HAIKU_5_5` | $45 |
| `claude-sonnet-5-5` | `CLAUDE_SONNET_5_5` | $25 |
| `jev-*` (every Jev version) | `JEV` | $20 |
| `web_search` (Claude's web search tool) | `WEB_SEARCH` | $10 |

A month the owner raises is set by env for that month only. Remove the variable afterwards and the default comes back.

A value that isn't a number is ignored and the default applies. A typo therefore never lifts a limit, and at the daily default of 0 it stops paid calls.

## How spend is counted

- Spend is read from the usage logs (`llm_calls_YYYYMMDD.jsonl`) for the current UTC month, at what each call was billed. That is `billed_usd`: 0 on a free-tier Gemini key, the list price otherwise.
- Days and months are UTC, the zone the usage rows are written in.
- Failed calls cost nothing.
- A successful call with no sourced price in `prices.yaml` adds nothing, because no cost is assumed. It is counted as `unpriced_calls`, so the gap shows.

## Using it in code

```python
from llm.usage.budget import BudgetExceeded, require_budget

try:
    require_budget(model="claude-haiku-5-5", stage="analyze-light", estimate_usd=0.01)
except BudgetExceeded as exc:
    logger.warning("{}", exc)  # "skipped: daily budget 0"
    raise SystemExit(0)
```

`check_budget(...)` returns the same decision without raising. It says which limits blocked the call, and the spend and limit of each.

## From the command line

```bash
python -m llm.usage.budget --model claude-haiku-5-5 --stage analyze-light   # exit 0 fits, 3 doesn't
python -m llm.usage.report --month                                          # month-to-date spend per model against its limit
```

## Where it stands

- **Done ([#3031](https://github.com/getcommunityone/open-navigator/issues/3031), first part):**
  - the guard library;
  - the command-line check;
  - `llm.usage.report --month`.
- **Not wired yet:** no paid call path calls the guard, so nothing changes at run time until it is wired.
- **Next:** wire each paid call path:
  - analyze-light and the other `meeting_transcript_policy` stages;
  - the Open Publica rewrite;
  - Jev screens.
- **After that:**
  - the batch-jobs spend endpoint and page;
  - pricing `jev-*` in `gold.llm_call_cost`;
  - the nightly crawl's per-step cost summary.
