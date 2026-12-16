---
pr: 3644
branch: feat/3640-batch-job-run
title: "feat(batch-jobs): record every run and its duration on batch_job_run"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: Claude Code (full read; replaces the automated scan)
verdict: approve
---

# PR Review: record every run and its duration on batch_job_run

## Summary
Adds one parent row per batch run (command, status, start, finish, duration, exit code) with YouTube, GPU and dbt
details beside it, and shows stored durations on the Load tab. A first review asked for changes; all five points are
fixed in this branch.

## Findings, all fixed
- 🔴 `api/routes/deployments.py`: the duration lookup opened a blocking database connection inside async routes, so a
  slow database stalled every request. It now runs in a worker thread.
- 🔴 `core_lib/batch_job_run.py` `ensure_tables`: a process flag said the tables existed even after a savepoint rollback
  removed them. The database is now asked each time (test `test_tables_are_made_again_after_a_rollback`).
- 🟡 `api/batch_jobs/batch_job_db.py`: a failed setup was retried, with a warning, on every list call. Now tried once.
- 🟡 The stored command is scrubbed of passwords and keys (test `test_a_stored_command_has_no_password`).
- 🔵 The migration shared number 121 with another file. It is now `123_batch_job_run.sql`.

## Scans
- Secrets, fabricated data, personal data: clean. A run with no record shows a dash, not a computed number.
- Destructive data changes: none to existing tables. Re-recording a run replaces that run's own step rows.

## Checks
- 309 related tests pass, 6 skipped (they need a Postgres URL; the warehouse round trip was not run here).
- Required CI checks are read on the head commit before merging.

## Verdict
approve
