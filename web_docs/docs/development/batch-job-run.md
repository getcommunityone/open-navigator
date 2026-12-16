---
sidebar_position: 48
title: Batch job run history
description: The parent batch_job_run table, the YouTube, GPU, and dbt subtypes, and the per-model step rows.
---

# Batch job run history

Issue [#3640](https://github.com/getcommunityone/open-navigator/issues/3640).

Every recorded run has one row in `bronze.batch_job_run`. That row owns the full command line, status, start, finish, duration, and exit code. Details that belong to only one kind of run sit on a subtype. A dbt model's own time is a child row, not a column on the parent.

These tables are written by the application when a run finishes. dbt does not rebuild them.

| Table | Grain | Primary key | Foreign key |
|---|---|---|---|
| `bronze.batch_job_run` | one run of any kind | `id` | — |
| `bronze.batch_job_run_youtube` | one YouTube batch | `batch_job_run_id` | `batch_job_run.id` |
| `bronze.batch_job_run_gpu` | one GPU step | `batch_job_run_id` | `batch_job_run.id` |
| `bronze.batch_job_run_dbt` | one dbt invocation | `batch_job_run_id` | `batch_job_run.id` |
| `bronze.batch_job_run_step` | one dbt node inside that invocation | `id` | `batch_job_run_id` → `batch_job_run.id` |

`duration_seconds` on the parent is the seconds from `started_at` to `finished_at` when both are stored. A run that has not finished keeps that column null. The screen shows an em dash for a null duration. It does not invent one.

`batch_job_run_dbt` holds the dbt selector (or macro name), the target name (`dev`, `prod`, `neon`, or another profile output), the invocation id when `run_results.json` has one, and the project directory. The full command line stays on the parent.

`batch_job_run_step.node_name` is dbt's `unique_id`. Its duration is that node's own start-to-finish time from `run_results.json`. A model that takes forty minutes is its own step.

## What writes a row

| Kind | When a row is written | What is inserted |
|---|---|---|
| YouTube | `upsert_batch_job` saves `bronze.youtube_batch_job_runs` | parent + `batch_job_run_youtube` |
| GPU | `python -m llm.usage.load_bronze` loads `gpu_runs_*.jsonl` | parent + `batch_job_run_gpu`, in the same load as `bronze.bronze_gpu_run` |
| dbt | a Load-tab step whose key starts with `dbt-` finishes | parent + `batch_job_run_dbt` + one step per node |
| Load or Deploy | that orchestrator step, or the job itself, finishes | parent only |

`bronze.youtube_batch_job_runs` and `bronze.bronze_gpu_run` stay. Readers of those tables keep working. Migration `123_batch_job_run.sql` copies the rows that are already there. New YouTube and GPU writes update the old table and the new pair together. A failure to write the new pair does not roll back the old row.

A GPU step is still appended to the usage log by `llm.usage.gpu` first. It appears in `batch_job_run` when the log is loaded, which is the same moment it appears in `bronze.bronze_gpu_run`. The parent status for a loaded GPU row is `completed` because the log line is written after the step returns, including when the step raised. The log does not store a separate success flag.

## Which dbt invocations are covered

The Load tab records a dbt invocation when `hosting.deploy.run_deployment` finishes a `dbt-staging`, `dbt-gold`, or `dbt-questions` step. It reads `dbt_project/target/run_results.json` only when that file is newer than the step. A file left by an earlier invocation is ignored, and the parent row is still stored from the step's own start and finish, with no node steps.

An ad-hoc `dbt build` or `dbt run` typed at a shell is not recorded. There is no hook on the process that is already running, and this change does not wrap one. Dry runs are not recorded, because no command runs.

The Load and Deploy tabs (`/admin/batch-jobs?type=load` and `?type=deployment`) show the stored duration on the job and on each step. Opening a dbt step lists each node's duration. The Extract Transform tab uses `batch_job_run.duration_seconds` for a YouTube batch's elapsed time when that parent row exists.
