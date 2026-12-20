---
pr: 4898
branch: feat/4897-systemd-units
title: "feat(ops): one command installs the repo's systemd units and reports drift"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: subagent (python-packages-specialist, read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(ops): one command installs the repo's systemd units and reports drift

## Summary
The PR adds `python -m core_lib.systemd_units`. `status` compares the repo's systemd user units with
`~/.config/systemd/user`. `install` copies missing or changed units, backs up each copy it replaces, reloads systemd
and enables timers installed for the first time. On the warehouse machine `status` shows the drift named in #4897, and
`install --dry-run` plans exactly those six units, with `youtube-continuous` held back. The reviewer found no critical
issue. One important point and four minor ones were verified and fixed on the branch (500eeefcc). One nit is left.
Approve with nits.

## Scope of Change
- Files changed: 3 (+454 / -2, excluding this review file)
- Areas touched: packages (core-lib), web_docs
- Commits:
  - f1f5eba2d feat(ops): one command installs the repo's systemd units and reports drift
  - 78fc0b8e4 docs(pr-4898): auto-write rubric review [skip review]
  - 500eeefcc fix(ops): systemd_units uses the current checkout, shows boot-relative next runs, pairs a named timer with its service
- Range reviewed: `origin/main..500eeefcc`

## CI Status
| Check | Status |
|---|---|
| PR conventions (linked issue) | read before merge |
| Backend Tests (Python) | read before merge |
| Documentation Build (Docusaurus) | read before merge |
| API Types (OpenAPI -> TypeScript) | read before merge |
| Frontend Build (TypeScript + Vite) | skipped (no frontend change) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. No keys or `.env` content; the units themselves are unchanged.
- Fabricated data in a served path: clean. Nothing in `api/` or `web_app/` changes.
- Personal data / privacy: clean.
- Nonprofit and neutral: clean.
- Destructive or bulky data changes: clean. Nothing is deleted. A replaced unit is backed up first, and the docs give
  the undo.

## Strengths
- `status` only reads; `install --dry-run` changes nothing; every replaced unit gets a dated backup.
- An installed timer keeps its enabled or disabled state, so a timer the owner turned off stays off.
- A long-running service (the YouTube crawler) is never installed or started without being named.
- Unit names come from the repo's files, never from paths the user types, so nothing is written outside the unit folder.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- Fixed in 500eeefcc: `systemd_units.py`, `main`. `repo_root(__file__)` follows the editable install, so a run from a
  worktree compared main's unit files. It now uses the checkout of the current folder first (`find_repo_root(Path.cwd())`),
  then the package's. Verified: `status` from the worktree reads the worktree's files.

### 🔵 Nits / suggestions (Minor)
- Fixed in 500eeefcc: the next run for `job-watch.timer` (boot-relative `OnUnitActiveSec`) was blank, because
  `NextElapseUSecRealtime` covers only calendar timers. It now reads `systemctl --user list-timers`; `status` shows
  `job-watch.timer ... next Sun 2026-12-20 09:06:08 CST`.
- Fixed in 500eeefcc: `install topic-nightly.timer` copied only the timer and then enabled it. A timer named on its own
  now brings its service (`test_timer_named_alone_brings_its_service`).
- Fixed in 500eeefcc: a failed copy raised a traceback. It now logs the unit, reloads systemd and returns 1 without
  enabling anything.
- Fixed in 500eeefcc: `[Install]` in a comment made a service look long-running. It now matches only at the start of a
  line (`test_install_in_a_comment_is_not_a_standing_service`).
- Left: backup names use one-second stamps, so two installs in the same second would keep one backup. Not worth the
  code.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/4897-systemd-units`; `Closes #4897`; issue has all four parts, filed in Jira (SCRUM-2898) |
| Conventional Commits | Yes | With co-author trailer |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | Yes | `core_lib.systemd_units`, a `python -m` CLI; nothing in `scripts/` |
| dbt for transformations | n/a | No SQL |
| Docs | Yes | `web_docs/docs/development/start-all.md`, "Nightly timers" |
| Telemetry and logging | Yes | `loguru` |
| Tests | Yes | 8 tests, systemctl faked, temporary folders |
| Shared libraries | Yes | `pytest packages/core-lib/tests`: 386 passed, 1 skipped (before the fix commit; the fix touches only the new module) |

## Test Coverage
Status, the default install (standing service skipped, backup kept, installed timer's state kept), enabling a new
timer, a named stem, a timer named alone, `--dry-run`, an unknown name and `[Install]` in a comment: 8 passed. `ruff
check` and `ruff format` are clean. On the machine, `status` and `install --dry-run` were run, but not `install`; that
runs from `main` after merge.

## Verdict
approve-with-nits. Merge when the required checks are green.
