---
pr: 2036
branch: test/685-batch-jobs-stop-orphan-rows
issue: 685
verdict: approve
reviewer: Antigravity (research subagent rubric review)
date: 2026-12-06
---

# PR #2036 Review — `test(batch-jobs): cover Stop All clearing orphan running DB rows and queued launches`

## Verdict
`approve` — Zero blocking or should-fix findings. Both reviewer nits (case-sensitive check for `"Cancelled 2 running batch row(s)"` and asserting `step == "captions"` forwarding to `cancel_running_batches`) were addressed in this commit.

## Scope
- `api/routes/batch_jobs.py`: fix `stop_pipeline` so tombstoning an `awaiting_vpn` launch (`pid=None`) with zero cancelled DB rows reports stopping the queued launch instead of `"No running launch found"`, and capitalize `"Cancelled ..."` when only DB rows were cancelled.
- `tests/test_batch_job_stop_orphan_685.py`: CI-collected API + unit regression tests covering #685 (orphan running DB rows with no live PIDs, combined PID + DB row stop with `step` forwarding, `awaiting_vpn` queued launch stop, nothing-running response, and `cancel_running_batches` step filtering).

## Mandatory Scans (`.claude/review-rubric.md`)
- Secrets: Pass.
- Fabricated data in served paths: Pass (synthetic fixtures confined to `tests/`).
- Personal data / privacy & data ethics: Pass.
- Destructive or bulky data changes: Pass.
- Repo rules (`AGENTS.md` / `CLAUDE.md`): Pass (`Closes #685`, Conventional Commits, valid branch name, no new `scripts/`).

## Verification
- `pytest -q tests/test_batch_job_stop_orphan_685.py tests/test_batch_job_stage_controls_761.py tests/test_batch_job_launch_inactivity.py tests/test_api_batch_jobs.py`: 34 passed.
- `ruff check tests/test_batch_job_stop_orphan_685.py`: All checks passed.
