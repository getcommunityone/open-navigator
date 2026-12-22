---
pr: 4940
branch: fix/4933-jobs-checkout
title: "fix(jobs): run the nightly timers from their own checkout of main"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator + python-packages-specialist (read-only)
verdict: approve-with-nits
---

# PR Review: fix(jobs): run the nightly timers from their own checkout of main

## Summary
The nightly units ran from the shared working checkout, whose branch any session can switch. Each now runs from
`~/projects/open-navigator-jobs`: a locked worktree, detached at `origin/main`. An `ExecStartPre` brings it up to date
before each run, and jobs run under a shared `flock` so the code never changes under a running job. A failed update
stops the run and sends one alert a day. A live trial in a scratch folder found a real problem: git called the tracked
`data/cache` files deleted, which would have stopped every job. The fix for it is covered by a test. Approve with nits.

## Scope of Change
- Files changed: 11 (new `core_lib.jobs_checkout` + tests, `systemd_units` status line, 7 units, `start-all.md`)
- Areas touched: packages (core-lib, hosting, ingestion, llm systemd units), web_docs
- Range reviewed: `origin/main..fix/4933-jobs-checkout`

## CI Status
| Check | Status |
|---|---|
| Required checks | read before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** none. The YouTube cookies file is only linked, never read or logged.
- **Fabricated data and personal data:** none. Nothing here touches a served path.
- **Destructive changes:** one `unlink()`, and it removes only a link inside the jobs checkout, never what the link
  points to. `ensure_links` raises an error rather than replace a real file.
- **Trial cleanup:** after the scratch trial, `git worktree remove` deleted only the links; the main checkout's `.env`,
  `data/cache` and dbt files were checked and are intact.

## Strengths
- A job holds the lock shared and `update` asks for it exclusively without waiting, so a job never sees half-updated
  code.
- The venv `.pth` puts the jobs checkout's sources ahead of the main checkout's. The reviewer confirmed this, because
  every editable install is a plain path `.pth` file, with no import-hook installs.
- `data/cache`, `.env` and the logs stay shared, so every output lands where it did before.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- `gemini-free-daily.service`: systemd runs its `ExecStopPost` `load_pass2` even when the update in `ExecStartPre`
  failed. **Resolved by documenting it** in `start-all.md` as a named exception, next to `job-watch`. It runs on the
  `main` the checkout already has (an update only fails before moving it) and only loads turns that are already written.

### 🔵 Nits / suggestions (Minor)
- Holding the lock is never time-limited. A process that kept the lock fd past its job would leave the jobs on old main
  without an alert; `status` shows "N behind origin/main". An alert when the checkout is more than 2 days behind could
  follow.
- The tests fake git. The real-git path (sparse checkout, the `data/cache` link, the worktree config) was checked by
  the live trial, not by a temp-repo test.
- The `*.jsonl` globs in `free_daily_list`'s `ExecStartPre` are not expanded by systemd. This was already so on `main`.

## Repo-Rule Compliance
- Issue #4933 has all four parts; the settled contract was added as a dated comment, leaving the original text as is.
- Branch `fix/4933-jobs-checkout`, Conventional Commit, `Closes #4933`.
- New code is in `packages/` as a `python -m` module. Nothing is added to `scripts/`.
- The docs change ships in this PR (`start-all.md`).
- Units are installed only after merge, from a clean `origin/main` checkout.

## Test Coverage
`test_jobs_checkout_4933.py`, 12 tests: path mapping, links, update (clean, dirty, fetch fails with an alert, checkout
fails, lock held), once-a-day alerts, the env file and the skip-mark repair. The core-lib suite: 410 passed, 1 skipped.

## Verdict
approve-with-nits
