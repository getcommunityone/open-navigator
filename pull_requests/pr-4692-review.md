---
pr: 4692
branch: fix/4305-strip-stamps-backfill
title: "fix(ingestion): run the caption-stamp backfill through the dbt lock"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: python-packages-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: run the caption-stamp backfill through the dbt lock

## Summary

The PR makes the #4305 caption-stamp backfill CLI (`python -m ingestion.youtube.strip_caption_stamps`) safer in two
ways. It refuses `--apply` while the live staging view is older than the model SQL, which had put the stamps back.
Each batch also now runs through `hosting.dbt_guard`, so it cannot collide with another dbt build. The doc gains the
rebuild-views step and the dated batch timings. The review found one real bug, which is fixed on the branch: setting
`DBT_BIN` hid the guard's fallback to the main checkout's dbt. It also found a doc command that would have run dbt
outside `dbt_project/`, also fixed. The rest are nits. Verdict: approve-with-nits.

## Scope of Change

- Files changed: 3 (+92 / -22, not counting this review file)
- Areas touched: packages (ingestion), web_docs
- Commits:
  - `977d6863a` fix(ingestion): run the caption-stamp backfill through the dbt lock
  - `750a09fa1` test(ingestion): cover the stale staging-view refusal
  - `4156a3c22` docs(pr-4692): auto-write rubric review [skip review]
  - `c46104eee` fix(ingestion): let dbt_guard choose the dbt binary for stamp batches
- Range reviewed: `6279bbc4a..c46104eee`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pending on the review commit |
| Documentation Build | pending on the review commit |
| Backend Tests | pending on the review commit |
| API Types | pending on the review commit |
| PR conventions | pending on the review commit |

The merge waits for these to be green on the head commit.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean. No keys, tokens or credentialed URLs. Gitleaks passed in the pre-commit hook.
- **Fabricated data in a served path:** clean. Nothing in `api/` or `web_app/` changed. The timings in the doc are
  dated operator measurements, not served figures.
- **Personal data and privacy:** clean.
- **Nonprofit and neutral:** not applicable.
- **Destructive or bulky data changes:** clean. Bronze is untouched and nothing under `data/cache/` is deleted. The
  only writes are the existing bounded dbt batch (default is count-only), now behind the one-build lock and the
  stale-view refusal.

## Strengths

- It fails closed. A stale view now stops the run with exit code 2 instead of silently writing stamps back.
- It reuses the shared `hosting.dbt_guard` (#3751) rather than adding a second lock.
- The doc records the measured speed and the projected finish time ("measure, then multiply", `AGENTS.md`).

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

- **Fixed on the branch (`c46104eee`):** `strip_caption_stamps.py`, `run_dbt_batch`.
  - **Problem:** `env.setdefault("DBT_BIN", resolve_dbt_bin(root))` always set `DBT_BIN`. In a checkout with no dbt
    env, `resolve_dbt_bin` returns a bare `"dbt"`, which overrode `hosting.dbt_guard.dbt_bin()`'s fallback to the
    main checkout's `dbt_project/.venv_dbt`.
  - **Verified** by reading both resolvers: `dbt_guard.dbt_bin` checks `DBT_BIN`, this checkout, the git common dir's
    checkout, then PATH. `resolve_dbt_bin` stopped at this checkout and then returned `"dbt"`.
  - **Fix:** the env var is no longer set and `resolve_dbt_bin` is removed, so the guard picks the binary.
- **Fixed on the branch (`c46104eee`):** `transcript-caption-stamps.md`, the "Or call dbt through the one-build lock"
  command.
  - **Problem:** `dbt_guard` execs dbt in the current folder and passes no `--project-dir`, so the command run from
    the repo root would not find `dbt_project.yml`.
  - **Verified** in `dbt_guard.main`, which calls `os.execvpe(binary, [binary, *args], env)` with no change of folder.
  - **Fix:** the doc now runs `cd dbt_project` first.

### 🔵 Nits / suggestions (Minor)

- `strip_caption_stamps.py`, `staging_still_keeps_stamps`:
  - The probe is a bare `"regexp_replace" not in definition`. It holds today, because the model's only other regex
    call is `regexp_split_to_array`. An unrelated `regexp_replace` added to that model later would let a stale view
    pass. Matching the stamp pattern itself would be tighter.
  - Only `stg_bronze_event_youtube_transcript` is probed. That is the view `events_text_search` reads, and
    `event_documents` gets its text through `events_text_search`. The homeless and data-center views the doc lists
    don't feed either mart. Whether an old `int_event_documents__source` view could add stamps was not checked
    against the live warehouse.
- `packages/ingestion/pyproject.toml`: `hosting` isn't a declared dependency, though the CLI now runs
  `python -m hosting.dbt_guard`. It works in the uv workspace venv; a standalone install of `ingestion` would fail
  at run time.
- `test_strip_caption_stamps.py`: no test that `main()` returns 2 on a stale view, or that `wait_minutes` reaches the
  command. The helper itself is tested.
- Doc, the "2026-12-19" paragraph: the timings come from the session that wrote `977d6863a` and were not re-measured
  for this review. A 2,000-row batch finishing faster than a 200-row one suggests fixed overhead or a warm cache;
  worth a second timing before relying on the 17-hour figure.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #4305 has Problem, Done when, Contract and Read first, plus an Attributes table (OPS / OPS-1.2). `Refs #4305`, since the issue stays open until the backfill finishes. |
| Conventional Commits | ✅ | All commits typed and scoped; agent commits carry the co-author trailer. |
| No fabricated data | ✅ | Scan clean. |
| New Python in `packages/` | ✅ | A `python -m` CLI in `packages/ingestion`; nothing in `scripts/`. |
| dbt for transformations | ✅ | The stamp rewrite stays in dbt; Python only orchestrates. |
| Naming / Keys / Calendar years | n/a | No model or column changes. |
| Scope label / match evidence | n/a | No UI. |
| Docs | ✅ | The governed page `web_docs/docs/development/transcript-caption-stamps.md` is updated in the same PR. |
| Telemetry and logging | ✅ | loguru. |
| Tests | ✅ | The stale-view helper and the guard command prefix are tested. |
| Shared libraries | ✅ | The ingestion tests and `hosting`'s `dbt_guard` and nightly-guard tests were run locally. |

## Test Coverage

Run locally, with the worktree's `packages/*/src` on `PYTHONPATH` and the main checkout's venv:

- `pytest packages/ingestion/tests/test_strip_caption_stamps.py packages/hosting/tests/test_dbt_guard_3751.py packages/hosting/tests/test_nightly_guard_1825.py`:
  25 passed on `750a09fa1`.
- `pytest packages/ingestion/tests/test_strip_caption_stamps.py`: 8 passed on `c46104eee`.
- `ruff check` on the changed Python: clean. `ruff format --check` flags only lines already on `main`.
- Not run locally: the full `packages/hosting` suite, which builds dbt into a throwaway Postgres. Its result line
  was lost to output truncation, and Backend Tests in CI covers it. No dbt model changed, so no `dbt ls` was needed.
  No batch was run against the warehouse for this review.

## Verdict

**approve-with-nits.** The two real problems are fixed on the branch. Merge once the required checks are green on the
head commit.
