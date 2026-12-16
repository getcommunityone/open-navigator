---
pr: 4058
branch: feat/2183-openstates-monthly-schedule
title: "feat(batch-jobs): optional monthly schedule for the OpenStates refresh, off by default"
author: jcbowyer (cloud worker 3)
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 3)
verdict: approve-with-nits
---

# PR Review: feat(batch-jobs): optional monthly schedule for the OpenStates refresh, off by default

## Summary
Adds the optional schedule from #2183: the registry names `schedule: monthly_first` for `openstates_monthly`, a new
package CLI `python -m ingestion.sources.scheduled` runs due sources, and the sources API and panel show the schedule
and whether it is on. It is off unless `SOURCES_SCHEDULE_ENABLED` lists the key and `SOURCES_ALLOW_LAUNCH=1`, runs a
source at most once a day and one at a time, with the same free-disk floor as the page. Tests cover every gate with no
DB or subprocess. Approve with one nit.

## Scope of Change
- Files changed: 11 files changed, 368 insertions(+), 5 deletions(-)
- Areas touched: api, packages (ingestion), web_app, web_docs, tests
- Commits: b6977df feat(batch-jobs): optional monthly schedule for the OpenStates refresh, off by default
- Range reviewed: `a598a8200..b6977df`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | read from the PR before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data: clean (the panel shows only the registry schedule and the env switch).
  Personal data: clean. Destructive data changes: clean; the scheduled run calls the same restore, which never drops.

## Strengths
- Off by default twice over: the key must be listed and launches must be on. A billed source can't carry a schedule.
- The argv still comes only from the registry (#2144); the CLI takes no command from outside.
- New code lives in `packages/` as a `python -m` module, not `scripts/`.
- The run writes the page's status file, so the page's "last run" and "already running" gate both see it.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- Unlike a click on the page, the scheduled run does not force the warehouse URLs to the local database
  (`local_env` lives in `api/batch_jobs/`). Harmless for the OpenStates restore, which touches only the OpenStates
  server, and the doc says so; a future scheduled source that loads bronze would want that gate ported into the package.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch and PR name it | ✅ | `feat/2183-…`, `Refs #2183` |
| Conventional Commits | ✅ | |
| New Python in packages/, never scripts/ | ✅ | `ingestion.sources.scheduled` |
| Loguru in packages | ✅ | |
| No fabricated data | ✅ | |
| Docs with the change | ✅ | `development/openstates-monthly-refresh.md` |
| dbt untouched | ✅ | no hold needed |

## Test Coverage
`test_sources_scheduled_2183.py` (13 tests: off by default, due day, launch switch, once a day, one at a time, disk,
billed and unknown schedules, list vs `--run`), an API test for `schedule`/`schedule_enabled`, and a vitest case for
the label. Locally: 54 Python tests passed, vitest 6 passed, `tsc --noEmit` clean.

## Verdict
approve-with-nits: ready to merge once the required checks are green.
