---
pr: 3058
branch: fix/2993-dry-run-skips-llm-usage-load
title: "fix(batch-jobs): DRY_RUN=1 only counts the model-usage logs, never loads them"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: coordinator (independent agent review; replaces the automated #648 review)
verdict: approve-with-nits
---

# PR Review: fix(batch-jobs): DRY_RUN=1 only counts the model-usage logs, never loads them

## Summary
The batch-jobs wrapper `youtube_run_priority_states_last_n.sh` used to run `python -m llm.usage.load_bronze` at the
end of every model step, even under `DRY_RUN=1`, so a dry run wrote to `bronze.bronze_llm_call` (#2993). This PR moves
that step into a `load_usage_logs` function. Under `DRY_RUN` the function prints a line and calls the loader with
`--dry-run`. That path returns its row counts before `psycopg2` is imported, so it can't open a connection. Real runs
behave as before. The change meets both Done-when lines, the tests catch the bug, and the governed doc page is
updated. Verdict: approve-with-nits. The one nit doesn't block the merge.

## Scope of Change
- Files changed: 3 (+122 / -6)
- Areas touched: packages (`packages/scrapers/scripts/` shell wrapper), root tests, web_docs
- Commits:
  - db9849c8f fix(batch-jobs): DRY_RUN=1 only counts the model-usage logs, never loads them
  - cc07995fd docs(pr-3058): auto-write rubric review [skip review] (CI bot; this file replaces it)
- Range reviewed: `8dab56ed0..cc07995fd`

## CI Status
These are the checks on code commit `db9849c8f`. CI was re-running on `cc07995fd`, which adds only the bot's review
file, when this review was written.

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | in progress |
| API Types (OpenAPI -> TypeScript) | in progress |
| PR conventions (linked issue) | pass |
| CodeQL | neutral / pass (python in progress) |

Before merging, Backend Tests and API Types must be green on the latest head.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. The test writes a fake log row (`llm_call_id: "a"`) only under `tmp_path`.
- Fabricated data in a served path: clean. Nothing in `api/` or `web_app/src/` changed.
- Personal data / privacy: clean.
- Destructive or bulky data changes: clean. The PR removes a warehouse write from a dry run.

## Strengths
- The fix uses the loader's existing `--dry-run` mode, which returns before the `psycopg2` import and the migration
  apply. No new code path was needed.
- The test cuts the real shell function out of the script and runs it with a fake interpreter. It doesn't copy the
  logic, so it tests what ships.
- `test_the_script_runs_the_usage_step_through_the_function` checks that every non-comment call to
  `llm.usage.load_bronze` sits inside the guarded function. A new unguarded call added later would fail the test.
- `test_loader_dry_run_never_opens_the_database` blocks `psycopg2` in `sys.modules`, which proves the dry run never
  reaches the driver.
- The `DRY_RUN` check (`[[ -n "${DRY_RUN:-}" ]]`) works the same way as the script's six other `DRY_RUN` branches.
- The doc paragraph in `llm-usage-tracking.md` now describes the `DRY_RUN=1` behaviour.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `tests/test_batch_job_dry_run_usage_2993.py:26-33`. Against `origin/main`'s script, all 10 shell tests fail at
  `_function("load_usage_logs")` with "not found". They don't fail because main's script would actually load during a
  dry run. They still guard against the bug coming back: the structure test requires every loader call to go through
  the function, and the behaviour tests run that function. A reader should know, though, that the "fails before" proof
  comes from a structural check. I verified this by copying main's script and the new test into a scratch tree:
  10 failed, 1 passed. No change is needed.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/2993-…`. The body says `Closes #2993`. The issue has Problem, Done when, Contract and Read first. |
| Conventional Commits | Yes | `fix(batch-jobs): …` |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | Yes | Nothing added under top-level `scripts/`. The edited shell wrapper already lived in `packages/scrapers/scripts/`. |
| dbt for transformations | N/A | |
| Naming | N/A | |
| Keys | N/A | |
| Calendar years | N/A | |
| Scope label matches filter | N/A | |
| Match evidence on filtered tiles | N/A | |
| Docs | Yes | `web_docs/docs/development/llm-usage-tracking.md` updated in the same PR |
| Telemetry and logging | Yes | The loader logs with loguru. The wrapper echoes its `DRY_RUN` line. |
| Tests | Yes | Regression test added. It fails against main's script. |
| Shared libraries | Yes | No library code changed. The `llm` usage tests were run anyway (below). |

## Test Coverage
- Done when 1, skip or dry-run the loader under `DRY_RUN=1` and log it: `test_dry_run_only_counts_and_says_so` covers
  the steps each, all, analyze, reports-light and analyze-full. It checks that the only call is `--dry-run` and that the
  log line is printed.
- Done when 2, a test shows no insert: `test_loader_dry_run_never_opens_the_database` checks that the counts have no
  `*_inserted` keys and that the driver is never imported.
- Real runs still load: `test_a_real_run_loads`. Steps without model calls never call the loader:
  `test_steps_without_model_calls_skip_the_loader`.
- Run locally in the worktree:
  - `PYTHONPATH=.:packages/llm/src .venv/bin/python -m pytest tests/test_batch_job_dry_run_usage_2993.py tests/test_batch_job_days_window_2988.py tests/test_analyze_billing_stop_773.py packages/llm/tests/test_usage.py -q`: 80 passed.
  - The same new test file against `origin/main`'s script: 10 failed, 1 passed (the loader-only test).
  - `ruff check` and `ruff format --check` on the new test: clean. `bash -n` on the script: OK.
- Not run: the script end to end. A real `DRY_RUN` run still needs the warehouse to list jurisdictions, and this
  review made no database calls.

## Verdict
**approve-with-nits.** Nothing blocks the merge. It is ready once Backend Tests and API Types finish green on the
latest head.
