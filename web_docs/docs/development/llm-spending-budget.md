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

A per-step limit **replaces** the daily limit for that step. With `LLM_DAILY_BUDGET_USD=0` and `LLM_BUDGET_USD_ANALYZE_LIGHT=5`, analyze-light may spend $5 a day and every other step still spends nothing. The monthly limits still hold it.

A model name with a date or suffix counts on its line: `claude-haiku-5-5-20261201` is held by the `claude-haiku-5-5` limit.

A value that isn't a finite number (a typo, `inf`, `nan`) is ignored and the default applies. A typo therefore never lifts a limit, and at the daily default of 0 it stops paid calls.

## Asking the owner to spend

Every request to spend money gives the run's cap, the monthly budget and the month-to-date spend, in total and for the
model the run uses, and says whether a limit is already passed or the run would pass it (owner, 2026-12-15,
[#3974](https://github.com/getcommunityone/open-navigator/issues/3974)). Run `python -m llm.usage.report --month` just
before asking. The rule is in `AGENTS.md`, "GPU and paid compute".

## How spend is counted

- Spend is read from the usage logs (`llm_calls_YYYYMMDD.jsonl`) for the current UTC month, at what each call was billed. That is `billed_usd`: 0 on a free-tier Gemini key, the list price otherwise.
- Days and months are UTC, the zone the usage rows are written in.
- Failed calls cost nothing.
- A successful call with no sourced price in `prices.yaml` adds nothing, because no cost is assumed. It is counted as `unpriced_calls` and every check logs a warning, so the gap shows. Add the model's price to `prices.yaml` to bring it under the budget.
- Days and months follow each call's time converted to UTC.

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
python -m llm.usage.budget --model claude-haiku-5-5 --soft                   # always exit 0; prints "skipped: …" (for set -e launchers)
python -m llm.usage.report --month                                          # month-to-date spend per model against its limit
python -m llm.usage.report --steps --since 2026-12-16                       # each step's calls, meetings and cost, then a total
```

### Each step's meetings and cost, for the nightly report

`python -m llm.usage.report --steps --since <day> [--until <day>] [--json]` prints one row per step, then a `TOTAL`
row: `call_count`, `ok_call_count`, `failed_call_count`, `meeting_count`, `unpriced_call_count` and `billed_usd`.

- A row's step is its launcher `step` (`analyze-light`, `reports-light`, …). Rows with no step (the Open Publica rewrite,
  the Jev screen, and rows logged before the step label) are reported under their prompt `stage`.
- `meeting_count` counts distinct meetings (`video_id`) the step called a model for, failed calls included.
- `billed_usd` adds only successful calls with a sourced price; a call without one is counted in `unpriced_call_count`
  and adds nothing, so no cost is guessed.
- It reads the usage logs (the JSONL files), so it works before `llm.usage.load_bronze` or a dbt rebuild has run.
  `--by step` also adds a `step` column to the ordinary report.

## In the batch jobs

The analyze launcher (`packages/scrapers/scripts/youtube_run_priority_states_last_n.sh`, every Analyze and Reports step,
light and full, and the per-jurisdiction `each` and `all` runs) asks the guard before each jurisdiction:

```bash
python -m llm.usage.budget --model <the step's model>
```

- The model is the one the step calls: `LIGHT_MODEL` (default `claude-haiku-5-5`) on the light tier, else
  `GEMINI_FLASH_LITE_MODEL`, then `GOVERNANCE_GENAI_MODEL`, then `gemini-2.5-flash-lite`, the worker's own fallback.
- It names its step (`--step analyze-light`, `reports-light`, `analyze-full` or `reports-full`) and starts the worker
  with `LLM_USAGE_STEP` set to it, so every usage row the worker writes carries `step` next to its prompt `stage`
  (`part1`, `part2`, `report`). `LLM_BUDGET_USD_<STEP>` (for example `LLM_BUDGET_USD_ANALYZE_LIGHT=5`) then
  replaces the daily limit for that step and is compared with that step's own spend today. Without one, the check
  holds the daily limit for all steps and the monthly limits. The worker's own per-meeting check reads the same
  `LLM_USAGE_STEP`, so it sees the step's limit too.
- Any check made inside a launched step reads `LLM_USAGE_STEP` the same way: when that step has its own limit, the step's
  limit replaces a stage limit; when it has none, a stage limit (`LLM_BUDGET_USD_OPENPUBLICA_REWRITE`) still holds.
- Rows written before the step label existed (before 16 Dec 2026) have no `step`. They count toward the daily and monthly
  totals but not toward any step's own spend, so on the first day a step's limit can undercount what it spent earlier
  that day.
- When the call doesn't fit, the step makes no paid call. It writes one line,
  `STOP: budget: skipped: daily budget 0 (claude-haiku-5-5, exit 3); skipping the remaining jurisdictions`, then
  the spend against each limit. No later jurisdiction starts, and the step exits 0. The day's budget running out in the
  middle of a run stops it the same way, before the next jurisdiction.
- If the check itself fails (any exit other than 0 or 3), the step stops the same way, with `check failed:` and the
  last line of the error: no proof of budget, no paid call.
- A dry run (`DRY_RUN=1`) makes no paid call and skips the check.

**At the default `LLM_DAILY_BUDGET_USD=0`, the nightly analyze and reports steps call no paid model.** Captions and
the catalog still run. To let them run, set a daily budget in the environment that starts the jobs (for example
`LLM_DAILY_BUDGET_USD=5`).

### Inside the analysis, before each meeting

`python -m llm.gemini.meeting_transcript_policy` asks the guard itself before every meeting's Part 1 call
(`budget_stop_reason`), so a long jurisdiction stops at the next meeting rather than running to its end:

- It checks the run's `--model` with stage `part1`, the stage its usage rows carry, so `LLM_BUDGET_USD_PART1` is a
  step limit for it. Each call is logged as it finishes, so every check sees the run's spend so far.
- When the next meeting doesn't fit, it logs `STOP: budget: skipped: … (before <video id>)` and ends the run cleanly
  (exit 0) with the meetings already done. A single `--video-id` run stops the same way.
- No check with `--transcript-only` (nothing is sent) or for a Gemini model: Gemini picks a free or paid key per
  call from its key pool, and the launcher's per-jurisdiction check still holds it.

### Open Publica rewrite and Jev screen

The two Open Publica jobs ask the guard themselves, in Python, before each paid request:

- **Rewrite** (`python -m llm.openpublica.rewrite submit`, Claude batches): before each batch it checks the batch's
  worst case, every request's input (about 4 characters a token) plus `MAX_TOKENS` of output, at the model's batch
  price. A batch's usage is logged only when it is collected, so every request still in an uncollected batch (an
  earlier run's, or this run's) is added to the estimate at the run's average worst case per request.
- **Jev screen** (`python -m llm.openpublica.jev_screen`): before each meeting it checks the meeting's input at Jev's
  input price. Jev logs each call as it goes, so each check sees the run's spend so far.
- Both use their usage rows' own stage, so a step limit works for them: `LLM_BUDGET_USD_OPENPUBLICA_REWRITE` and
  `LLM_BUDGET_USD_OPENPUBLICA_JEV_SCREEN`. Jev is counted on the `jev-*` monthly line ($20).
- When a request doesn't fit, the job sends nothing more, logs `STOP: budget: skipped: …` with how many batches or
  transcripts were left, puts the reason in its summary's `stopped` field and exits 0. At the default budget of 0 it
  doesn't even open a client, so no API key is needed.
- A model with no sourced price in `prices.yaml` adds 0 to the estimate; the daily and monthly limits still hold.
- `--dry-run` sends nothing and skips the check.

## On the batch-jobs page

The **Budget** panel, under Spend, shows today's spend against the daily budget (and says plainly when paid jobs are
refused) and this month's spend per model against its limit, with the total. It reads
`GET /api/batch-jobs/llm-budget` (admin), which reads this machine's usage logs, the same numbers the guard checks:

```json
{
  "month": "2026-12", "day": "2026-12-15",
  "daily_limit_usd": 0, "daily_spent_usd": 0, "paid_jobs_blocked": true, "blocked_by": ["daily"],
  "lines": [{"model": "claude-haiku-5-5", "call_count": 0, "unpriced_call_count": 0, "spent_usd": 0, "limit_usd": 45}],
  "total": {"model": "total", "call_count": 0, "unpriced_call_count": 0, "spent_usd": 0, "limit_usd": 200}
}
```

`paid_jobs_blocked` is true when the daily or the monthly total is reached; `blocked_by` names each limit reached
(`daily`, `monthly`, or `monthly <model>`, which stops only that model's jobs). `limit_usd` is `null` for a model with no limit of its own, and the page shows a dash, never $0. Today's and the last
7 days' spend per stage stay in the Spend panel (`GET /api/batch-jobs/spend`, from `gold.llm_cost_daily`).

## Where it stands

- **Done ([#3031](https://github.com/getcommunityone/open-navigator/issues/3031)):**
  - the guard library, the command-line check and `llm.usage.report --month` (first part, #3811);
  - the guard in the analyze launcher, and the Budget panel with `GET /api/batch-jobs/llm-budget` (second part);
  - the guard in the Open Publica rewrite and Jev screen (third part);
  - the check inside `meeting_transcript_policy` before each meeting (fourth part).
  - a `step` label on usage rows (`LLM_USAGE_STEP`, set by the launcher; `step` in `bronze.bronze_llm_call`), and
    `check_budget(step=…)` / `--step`: a step's limit is looked up first, then the stage's, then the daily total
    (fifth part, 16 Dec 2026).
  - `jev-*` is priced in the dbt seed `llm_model_price` (the `jev-` prefix, from `prices.yaml`), and `llm_call_cost`
    matches a model by its longest price prefix, so Jev calls are priced once `gold.llm_call_cost` is rebuilt.
  - `llm.usage.report --steps`: each step's calls, meetings and billed cost, then a total, for the nightly report
    (sixth part, 16 Dec 2026).
- **Next:**
  - the nightly crawl skill (`.claude/commands/nightly-crawl.md`) prints `llm.usage.report --steps --since <today>` in
    its final report. That file is an agent instruction, so the owner makes the change;
  - checking that the nightly step 4 rebuild of `llm_call_cost` and `llm_cost_daily` (already in the skill) runs, so
    `gold.llm_call_cost` has rows after 2026-12-09.
