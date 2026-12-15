---
pr: 3638
branch: fix/3414-dead-launch
title: "fix(batch-jobs): a launch that dies without an exit status shows as stopped"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: fix(batch-jobs): a launch that dies without an exit status shows as stopped

## Summary
`GET /api/batch-jobs/launch` now returns `launch_steps`, and a step whose process is gone with no numeric exit code is `vanished`. The batch-jobs page says "Stopped: the process ended without an exit status", with the last log line, its time, and Resume. Auto-resume logs why a row leaves `launch.json`, writes a `vanished` marker when the child left no `.exit` file, and a lock stops two polls from overwriting each other. The 08:50 ET SIGTERM is traced in the issue: the wrapper wrote exit 143, which our process-group kill would not have allowed, so that signal is not from `_kill_launch`. Verdict is approve-with-nits. The nits do not change the dead-versus-quiet behaviour the issue asks for.

## Scope of Change
- Files changed: 8 (7 excluding `web_app/src/lib/api.types.ts`; +635 / -29)
- Areas touched: api, web_app, web_docs
- Commits:
  - `14cc244df` fix(batch-jobs): show a dead launch as stopped instead of quiet
  - `b2ee8d5d3` merge(main): bring fix/3414-dead-launch up to date with origin/main
- Range reviewed: `b931077948a3a9a2564aa15614db69aa53c2054a..b2ee8d5d347035ad1d18fa3c5baf20bacead2b0c`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review |
| Documentation Build | pending at review |
| Backend Tests | pending at review |
| API Types | pending at review |
| PR conventions | pending at review |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. No keys, tokens, passwords, or cookies in the diff.
- Fabricated data in a served path: clean. The page renders the API's last log line. The test fixture repeats a real Discover log line; it is not a served default.
- Personal data: clean. No private person, home, or contact data.
- Privacy and data ethics: clean. No scraper identity change, no contact, no minor.
- Destructive or bulky data: clean. No cache deletion, no warehouse change, migration 119 is not applied.

## Strengths
- The contract field is `launch_steps` with `state` and `ended_reason`, and a missing exit file still reads as vanished after the row has left `launch.json` (the 12-hour case).
- Drop reasons are the three the issue names, and each has a test.
- The file lock covers the status poll that used to lose a just-resumed launch.
- The page copy is one constant, used in the banner and on the stage row, and the inactivity warning remains for a live quiet step.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `web_app/src/pages/BatchJobStatusPage.tsx` Resume calls `runLaunch` with the filter currently on the page, not the states stored on the dead launch. Same as the existing Run button. A dead "all states" Discover resumed while the filter is one state starts the smaller run.
- `api/routes/batch_jobs.py` `_launch_step_statuses` treats the newest log with no `.exit` file as vanished even when `launch.json` has no row. That is how a dropped launch stays visible. A process started outside the API, still writing that log, would also read as stopped. The 2026-12-12 hand restart wrote an `.exit` when it finished, so it does not trip this.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/3414-dead-launch`. PR body says `Closes #3414`. Issue has Problem, Done when, Contract, Read first, and the Attributes table is on the PR. |
| Conventional Commits | Pass | `fix(batch-jobs): ...` The merge commit is a merge from main. |
| No fabricated data | Pass | Scan clean. |
| New Python in `packages/` | Pass | Change is in `api/`, not `scripts/`. |
| dbt for transformations | Pass | No SQL change. |
| Naming | Pass | No new place or URL columns. |
| Keys | Pass | No public model. |
| Calendar years | Pass | No year column. |
| Scope label matches filter | Pass | Launch page filter is unchanged. |
| Match evidence on filtered tiles | Pass | Not a content filter. |
| Docs | Pass | Section added to `web_docs/docs/development/batch-load-tab.md`. |
| Telemetry and logging | Pass | Drop and signal lines use loguru. |
| Tests | Pass | Dead-pid state, the three drop reasons, and the wrapper trap. |
| Shared libraries | Pass | `packages/` not changed. |

## Test Coverage
- `pytest` 54 passed, including `tests/test_batch_job_launch_vanished_3414.py` and the existing launch, days-window, stage-control, and stop tests.
- `vitest run src/lib/launchVanished.test.ts`: 2 passed.
- `tsc --noEmit` in `web_app`: clean.
- The admin page was not clicked in a browser. This worktree is not the checkout on ports 5173 and 8001.
- Documentation build was not run locally. The change is one section in an existing page.

## Verdict
approve-with-nits. Nothing blocking. Merge when required CI is green.
