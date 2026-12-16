---
sidebar_position: 30
title: LLM and GPU usage tracking
description: How every model call and GPU step is recorded, and how to read the numbers.
---

# LLM and GPU usage tracking

Every model call and every GPU step writes one usage row, so a model, prompt or batching choice can be compared on
measured numbers. The work is logged in [#262](https://github.com/getcommunityone/open-navigator/issues/262). The
code is `packages/llm/src/llm/usage/`.

## What is recorded

| Record | One row per | Written by | What it holds |
|---|---|---|---|
| Model call | call, after its retries | `call_gemini_text` (Gemini and DeepSeek), the local Gemma backend | input, cached input, output and thinking tokens; latency including retries; attempts; outcome |
| GPU step | step wrapped in `gpu_run(...)` | WhisperX diarization, a local Gemma generation | wall time, GPU count and name, GPU-hours, mean utilization, peak memory, energy |

A failed call is recorded too, because its latency and attempts are what the retries cost. A count the API does not
report is stored as null. It is never estimated.

Rows are appended and flushed + `fsync`ed on every call to JSON-lines files under `LLM_USAGE_LOG_DIR` (or its alias
`LLM_USAGE_DIR`), defaulting to `<main_repo_root>/data/logs/llm_usage/` (#1403). When the package is imported from a
linked git worktree, the default resolves through `.git` worktree metadata to the main checkout so worktree runs do not
split logs across checkouts, and per-call `fsync` ensures rows survive an abrupt process exit or container restart:

- `llm_calls_YYYYMMDD.jsonl`
- `gpu_runs_YYYYMMDD.jsonl`
- `gpu_samples/<gpu_run_id>.csv`, the raw `nvidia-smi` samples for one step

The transcript pipeline also stores each Part 1 call's numbers in the meeting's `*.meta.json`, under `usage`.

Set `LLM_USAGE_LOG=0` to turn recording off. A recording failure is logged as a warning and never stops a run.

## Labelling calls

A caller labels the calls it makes with `llm_call_context`. Only `stage`, `video_id`, `jurisdiction_id` and
`api_mode` are kept, so a prompt or transcript cannot reach the log by accident.

```python
from llm.usage.calls import llm_call_context

with llm_call_context(stage="part1", video_id=video_id, jurisdiction_id=jurisdiction_id):
    result = call_gemini_text(...)
result.usage.thinking_token_count
```

A GPU step is wrapped the same way. On a machine with no `nvidia-smi`, or with `device="cpu"`, it records nothing.

```python
from llm.usage.gpu import gpu_run

with gpu_run("whisperx_diarization", device=args.device, video_id=video_id):
    diarize_audio_whisperx(...)
```

## Reading the numbers

```bash
python -m llm.usage.report                      # by day, model and API mode
python -m llm.usage.report --since 2026-11-01 --by stage
python -m llm.usage.report --json
```

To query them in Postgres, load the logs. The loader applies migration `111_create_bronze_llm_usage.sql` if the
tables are missing, and a re-run adds only new rows.

```bash
python -m llm.usage.load_bronze --dry-run
python -m llm.usage.load_bronze
```

| Table | Grain | Primary key |
|---|---|---|
| `bronze.bronze_llm_call` | one model call | `llm_call_id` |
| `bronze.bronze_gpu_run` | one GPU step | `gpu_run_id` |

The same load also writes each GPU row's start, finish, and duration onto `bronze.batch_job_run`, with the GPU-only columns on `bronze.batch_job_run_gpu`. `bronze.bronze_gpu_run` stays. See [Batch job run history](./batch-job-run.md).

## Cost

Cost is not stored. The report multiplies the token counts and GPU-hours by the prices in
`packages/llm/src/llm/usage/prices.yaml`, so a corrected price reprices all history.

A price is used only when it has a value, a `source` and a `read_date`. Anything else shows as a dash. The Gemini
rates, interactive and batch, come from Google's Gemini API pricing page (paid tier, text rates, read
November 14, 2026; #266). A rate can end: `valid_until` is the last day it applies, and a call after that day shows
no cost until the new rate is added (Google doubles the 3.6 and 3.8 Flash rates on January 1, 2027; #333). Gemma 4
has no paid price (Google offers it on the free tier only). DeepSeek prices by time of day, so its entries
(`deepseek-flash`, `deepseek-v4-pro`, and the legacy name `deepseek-v4-flash`) carry `peak` hours and an `off_peak`
rate. A call is priced at the rate for its UTC time, and a call with no time of day shows no cost. Peak is 01:00 to
04:00 and 06:00 to 10:00 UTC on weekdays. DeepSeek also makes Chinese public holidays off-peak; those dates aren't
recorded, so on them the estimate errs high (read November 14, 2026; #328). `deepseek-chat`, the name used before,
is no longer listed, so its calls show no cost. Google has deprecated `gemini-2.5-flash`: from December 1, 2026 its calls are billed as
`gemini-3.5-flash-lite` (#329). The GPU prices are estimates of what the GPU time would rent for on a cloud (a
Colab or Kaggle GPU is paid in compute units or not at all).

## Decision: the same method as health-transformation-lab-nlp

The method follows the health-transformation-lab-nlp project, so the two projects' numbers can be read the same
way: token counts taken from the API's own response, an `nvidia-smi` loop sampled to a CSV, GPU-hours as session
time by GPU count, and a prices file where every price carries its source and the date it was read.

Two things differ, on purpose:

- **Where the rows go.** That project puts token counts on OpenTelemetry spans. Here the pipelines are standalone
  package CLIs, which this repository logs with loguru (`CLAUDE.md`), so the rows go to JSON-lines files and a bronze
  table. OpenTelemetry stays for the FastAPI service.
- **Cost is derived, not stored.** That project stores an estimated cost on each run. Here the report computes it,
  so no row holds a cost computed from a price that was later corrected.

## The governance pipeline

The governance (Colab) pipeline calls the Gemini API directly in `gatekeeper_triage.py` and
`governance_meeting_llm.py`, through its own retry wrapper (`governance/genai_quota_retry.py`). Given a `model`,
that wrapper writes the same usage row (#268). Each call is labelled by stage: `gatekeeper`, `shield`, or the demo
that made it (`demo1` to `demo4`, set by the demo runners in `colab_demos.py`), else `governance`.

## In dbt

`bronze.bronze_llm_call` and `bronze.bronze_gpu_run` are dbt sources (#268):

| Model | Grain | Key |
|---|---|---|
| `stg_llm__call` (view) | one model call | `llm_call_id` |
| `stg_llm__gpu_run` (view) | one GPU step | `gpu_run_id` |
| `llm_usage_daily` (gold, contract enforced) | one day (UTC), model and API mode | (`usage_date`, `model`, `api_mode`) |

Both staging views build empty until `python -m llm.usage.load_bronze` creates the bronze tables, so `dbt build`
passes before any usage is loaded. `llm_usage_daily` has no cost column, for the reason above, and is not published
to `public`.

### Cost tables (#2072)

Cost lives in two gold tables, priced in SQL from seeds that are generated from `prices.yaml`:

| Model | Grain | Key |
|---|---|---|
| `llm_model_price` (seed) | model key, API mode, rate window (`all`, `peak`, `off_peak`) | (`model_key`, `api_mode`, `rate_window`) |
| `llm_price_peak_window` (seed) | model key, ISO weekday, UTC start | (`model_key`, `weekday`, `start_utc`) |
| `llm_payment_source` (seed) | provider and first UTC day it applies | (`provider`, `from_date`) |
| `llm_call_cost` (gold) | one model call | `llm_call_id` |
| `llm_cost_daily` (gold) | day (UTC), provider, model, API mode, stage, how it was paid | all six |

- A database seeded before #4088 needs the new price column once, before the next `dbt seed`: `alter table
  seeds.llm_model_price add column if not exists audio_input_usd_per_1m numeric(12,6)`.
- Edit `prices.yaml`, then run `python -m llm.usage.price_seed --write` and `dbt seed --select llm_model_price
  llm_price_peak_window`. Without `--write` the command only checks and exits 1 when the CSVs are stale; a pytest
  does the same check.
- `llm_call_cost` prices a call the way `llm.usage.prices.call_cost_usd` does: the longest model-key prefix, the API
  mode, `valid_until` (UTC day), the DeepSeek peak or off-peak rate at the call's UTC time, and the cached rate only
  when cached tokens are present. `cost_usd` is null when no price applies or a needed token count is null. It is
  never guessed. A pytest compares the seed logic with `call_cost_usd` on fixtures. Rows can differ from the Python
  report by 0.000001 because SQL rounds half up.
- An audio call (stage `audio_transcribe` or `audio_extract`) is priced at the model's audio input rate,
  `audio_input_usd_per_1m`, when it has one (#4088). The log holds one input count, so the few prompt tokens are
  priced as audio too: the cost errs slightly high.
- `llm_cost_daily.cost_usd` (list price) and `billed_usd` add up only the priced calls: read them together with
  `unpriced_call_count`, the calls that worked but have no price. A call that failed returned no tokens, so there is
  nothing to price, and it is counted in `failed_call_count` instead. A null provider or stage shows as `(none)`.
- Both are admin data in `gold`, not published to `public`.
- The tables only see what is in `bronze.bronze_llm_call`. The batch-jobs wrapper
  (`youtube_run_priority_states_last_n.sh`) and the nightly-crawl runbook run `python -m llm.usage.load_bronze` at the
  end, and `stg_llm__call` is a view over the bronze table, so rebuild `llm_call_cost` and `llm_cost_daily` to
  refresh the cost. Under `DRY_RUN=1` the wrapper runs the loader with `--dry-run` instead: it counts the log rows,
  logs that nothing is written, and leaves `bronze.bronze_llm_call` alone (#2993).

## DeepSeek thinking mode (#866)

DeepSeek turns thinking on by default, at effort `high`, and bills the thinking tokens with the output. The
DeepSeek call in `llm.gemini.genai_text_client` sent no thinking setting until #866, so every light analysis and
report call paid for it. The usage report for November 23 and 24, 2026 (`deepseek-flash`, stages `part1` and `part2`):

| | Tokens |
|---|---|
| Input | 52,162,224 (36,665,650 of them cache hits) |
| Output | 5,036,514 |
| Thinking | 22,836,836 |

Thinking was 82% of the tokens billed at the output rate. The report priced those two days at 24.01 USD.

Since #866 the call sends thinking **off**. `DEEPSEEK_THINKING` changes it:

| Value | Request |
|---|---|
| `off` (default) | `extra_body={"thinking": {"type": "disabled"}}` |
| `low`, `high`, `max` | `extra_body={"thinking": {"type": "enabled"}}` and `reasoning_effort` set to the value |

Any other value fails before a request is made. The report still shows a thinking column, so the effect of the
setting can be read from the next run: with `off` the column should be empty or zero for DeepSeek.

What this does not settle: whether answers are as good without thinking. The Gemini path ran these stages with
thinking off, but DeepSeek without thinking has not been compared on our prompts. Check a sample with
`python -m llm.gemini.public_comment_checks` before a large run, and set `DEEPSEEK_THINKING=low` if quotes stop
being found.

## Spend panel on the batch-jobs page (#2073)

`/admin/batch-jobs` shows a **Spend** panel for admins. It reads `GET /api/batch-jobs/spend?days=30`, which
reads `gold.llm_cost_daily` (see #2072) and returns:

- **Totals** for today, the last 7 days and the last 30 days (UTC days, today counting as day 1). A total sums
  what was billed (0 on a free-tier key), split into credit, paid and not recorded. It comes with the number of
  calls that had no price and the number that failed.
- **Last loaded**: the newest `called_at` in `bronze.bronze_llm_call`, that is, when the usage logs were last
  loaded. If the logs are stale, so is every number in the panel.
- **A table** of the last 7 days by day, stage and model, with calls, cost and how it was paid.

A cost that is unknown shows as "—", never $0, and a note says "N calls have no price on file". Money shows two
decimals, or four below $0.01. If `gold.llm_cost_daily` does not exist yet, the endpoint returns an empty result
and the panel shows dashes.

### How a cost was paid (#4088)

**Paid with** shows one of these:

| Shown | Meaning |
|---|---|
| Free tier | The call used a Gemini key tagged `free`. It cost nothing. |
| Credit | A credit covered it, for example one that comes with a plan. |
| Paid | Money we added covered it. |
| Not recorded | Nobody has confirmed which. |

The provider's answer to a call doesn't say whether a credit covered it, so the panel never works it out. To record
it, add a row to `dbt_project/seeds/llm_payment_source.csv`: the provider (`anthropic`, `gemini`, `typesafe` for Jev,
`deepseek`), the first and last UTC day it covers (leave the last day empty if it still applies), `credit` or `paid`,
and who confirmed it and when. Two ranges for one provider can't overlap; a dbt test checks that. A range covers every
call in it that isn't on a free-tier key, including calls logged before keys were tagged, so add a Gemini range only
when that is true. Then run `dbt seed --select llm_payment_source` and rebuild `llm_call_cost` and `llm_cost_daily`.
