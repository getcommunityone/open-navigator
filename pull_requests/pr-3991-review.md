---
pr: 3991
branch: fix/3967-batch-log-liveness
title: "fix(batch-jobs): label an ended run's launch log instead of showing it as live"
author: claude (cloud worker 6, round 5)
reviewed_at: 2026-12-16
reviewer: claude (self-review against the rubric, findings verified with tests)
verdict: approve-with-nits
---

# PR Review: fix(batch-jobs): label an ended run's launch log instead of showing it as live

## Summary
Closes #3967. The launch-log route now says whether the log's run is live (`is_live`), when it started, its exit code
and how it ended, and the Batch jobs page puts one plain line above an ended run's log, or says a job started
elsewhere is running when the step's files are still landing. A live log looks as before. Every Done-when line has a
test, and the governed doc is updated. Verdict: approve-with-nits.

## Scope of Change
- Areas touched: api (`api/routes/batch_jobs.py`), web_app (page, API type, new pure helper), tests, web_docs
- Range reviewed: `origin/main...fix/3967-batch-log-liveness`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | see PR checks |
| Documentation Build | see PR checks |
| Backend Tests | see PR checks |
| API Types | see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none. Log lines still pass through `redact_secrets`.
- Fabricated data: none. Times and codes come from the log's name and its `.exit` file; with none, the line says the run "ended without an exit status".
- Personal data: none.
- Destructive data changes: none. The route only reads `launch.json`, the log and its `.exit` file.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- An ended run that the owner stopped shows its exit code (usually "failed (exit 143)") rather than "stopped by the owner", because the liveness check reads the `.exit` file without the dropped `launch.json` row.
- "Job started elsewhere" is inferred from output files under 10 minutes old; a slow step that writes a file less often than that reads as "Not running" between files.

## Repo-Rule Compliance
| Rule | Status |
|---|---|
| Issue first, branch names it, `Closes #3967` | ✅ |
| No fabricated data | ✅ |
| Docs with the change (`batch-load-tab.md`) | ✅ |
| Conventional Commit | ✅ |
| Admin pages: this page reads `data/cache` on this machine, so it stays here (#3473 exception) | ✅ |

## Test Coverage
- `tests/test_batch_job_launch_log_liveness_3967.py` (7): failed and good ended runs, vanished run, live page launch, another step's live launch, a terminal job holding the log, an unstamped name.
- `web_app/src/lib/batchLaunchLogNotice.test.ts` (8).
- Local: `pytest tests -k batch` 200 passed, 3 skipped; `vitest` 8 passed; `tsc --noEmit` clean.

## Verdict
approve-with-nits
