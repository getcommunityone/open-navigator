---
pr: 2054
branch: perf/1658-discover-misses-report-states
issue: 1658
verdict: approve
reviewer: Antigravity (research subagent rubric review)
date: 2026-12-06
---

# PR #2054 Review — `perf(batch-jobs): read pipeline_report_states in discover_misses without running full stage report`

## Verdict
`approve` — Zero blocking or should-fix findings. Both reviewer nits (modernizing `pipeline_report_states` type annotations to `list[str] | None` / `-> list[str]`, plus adding `NULL` `state_code` and empty-cohort assertions to `tests/db/test_pipeline_report_states_1658.py`) were addressed in this commit.

## Scope
- `api/batch_jobs/batch_job_db.py`: add `pipeline_report_states(conn, cohort=None, *, _filters=None)` sharing `_PIPELINE_REPORT_ATTEMPTED_PREDICATE` with `pipeline_stage_report`.
- `api/batch_jobs/discover_misses.py`: use `pipeline_report_states` instead of `pipeline_stage_report` when `state` is unset, and short-circuit empty cohorts and empty state lists.
- `tests/test_discover_misses_1592.py` & `tests/db/test_pipeline_report_states_1658.py`: unit + ephemeral Postgres parity tests.

## Mandatory Scans (`.claude/review-rubric.md`)
- Secrets: Pass.
- Fabricated data in served paths: Pass.
- Personal data / privacy & data ethics: Pass.
- Destructive or bulky data changes: Pass.
- Repo rules (`AGENTS.md` / `CLAUDE.md`): Pass (`Closes #1658`, Conventional Commits, valid branch name).

## Verification
- `REQUIRE_DB_TESTS=1 pytest -q tests/test_discover_misses_1592.py tests/test_batch_job_stage_report_cohort.py tests/db/test_pipeline_report_states_1658.py`: passed.
- Live read-only warehouse parity verified across `None` (33,789 == 33,789, 24.6x faster), `priority` (4,660 == 4,660, 4.2x faster), and `data_centers` (161 == 161, 9.6x faster).
