---
pr: 4078
branch: feat/4022-fars-loader
title: "feat(ingestion): load NHTSA's FARS crash file into bronze"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: python-packages-specialist subagent (read-only) and coordinator (cloud worker 4)
verdict: approve-with-nits
---

# PR Review: feat(ingestion): load NHTSA's FARS crash file into bronze

## Summary
Adds `python -m ingestion.fars.load`, which reads only `accident.csv` from NHTSA's yearly FARS zip and upserts one bronze
row per crash, keyed on `(crash_year, st_case)`, with `is_final` for the Annual Report File year. It also adds the
layer's doc page. The reviewer found nothing blocking. One should-fix (a failed or blocked download escaped as a
traceback) and one nit (a cut-off download could leave a broken cached zip) are fixed in the review commit, with tests.
No download or load was run. Verdict: approve with nits.

## Scope of Change
- Files changed: 5 (+~520 / -0), plus this review
- Areas touched: packages (ingestion), web_docs
- Commits: f0c204f feat(ingestion): load NHTSA's FARS crash file into bronze; the review commit (fixes and this file)
- Range reviewed: `e4c39dc60..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | read on the head commit before merge |
| Documentation Build | read on the head commit before merge |
| Backend Tests | read on the head commit before merge |
| API Types | read on the head commit before merge |
| PR conventions | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. The DSN comes from the environment or `--dsn` and is never logged.
- Fabricated data: clean. The FARS figures in the doc page are the issue's own, read from the files on 2026-12-15.
  Test rows use a made-up state (99, "Testland").
- Personal data: clean. Only the crash-level file is opened; the person and vehicle files are never read. Bronze keeps the
  crash row whole (allowed, #2313), and serving is left to dbt with the issue's exclusions.
- Destructive data changes: none. The loader never deletes rows.

## Strengths
- The privacy rule is enforced by construction: `crash_csv_bytes` reads exactly one member, `accident.csv`.
- Truncation guard, dry run and cached zips follow the HRSA loader's pattern.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
- Fixed: `load.py` `main`: a `FeedError` (403 or 429) or HTTP error from `download()` escaped as a traceback. It now
  logs one line and exits 5 (`test_a_blocked_download_exits_cleanly`).
### 🔵 Nits / suggestions (Minor)
- Fixed: `download()` wrote the zip in place, so a cut-off write left a broken cache file. It now writes a `.part` file
  and renames it (`test_download_writes_through_a_part_file`).
- Fixed: when a later year fails the truncation guard, the log now says that the whole run is rolled back.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/4022-…`, `Refs #4022`; the issue has all four parts |
| Conventional Commits | ✅ | Co-author trailer present |
| No fabricated data | ✅ | Scan clean |
| New Python in `packages/` | ✅ | `ingestion.fars.load`, a `python -m` CLI as the contract names |
| dbt for transformations | ✅ | Raw JSONB only; typing left to staging |
| Naming | ✅ | Bronze `bronze_fars_accident` per the contract |
| Keys | ✅ | Bronze PK `(crash_year, st_case)`; the served mart's keys come with the dbt slice |
| Calendar years | ✅ | `crash_year integer` |
| Scope label / match evidence | n/a | No UI |
| Docs | ✅ | `web_docs/docs/development/fatal-crash-layer.md` |
| Telemetry and logging | ✅ | loguru |
| Tests | ✅ | 23 |
| Shared libraries | ✅ | New module only; the `packages/ingestion` suite runs in Backend Tests |

## Test Coverage
Local: `pytest packages/ingestion/tests/test_fars_load_4022.py` (23 passed); `ruff` clean. Not run: a real download
or load (owner's machine, per the issue).

## Verdict
approve-with-nits: merge once the four required checks are green.
