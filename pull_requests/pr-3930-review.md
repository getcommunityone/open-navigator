---
pr: 3930
branch: feat/2482-attendance-loader
title: "feat(ingestion): store meeting attendance in bronze with a per-file loader"
author: jcbowyer (cloud worker 5)
reviewed_at: 2026-12-16
reviewer: coordinator
verdict: approve
---

# PR Review: feat(ingestion): store meeting attendance in bronze with a per-file loader

## Summary
Second slice of #2482. Adds the bronze writer for `bronze.bronze_meeting_attendance` (matching the contract's grain
and PK), a merge of a meeting's minutes and roll call, and a `python -m` CLI that reads given files (dry run by
default). Mirrors `ingestion.meetings.roll_call.write_roll_call`. Tested with a fake connection and a real Postgres
round trip. Approve.

## Scope of Change
- Files changed: 3 (+~230 / -0) plus this review
- Areas touched: packages (ingestion) / web_docs
- Commits: 56d91d6 feat(ingestion): store meeting attendance in bronze with a per-file loader
- Range reviewed: `origin/main..feat/2482-attendance-loader`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean; the DSN comes from `--database-url` or `OPEN_NAVIGATOR_DATABASE_URL` (the local warehouse helper).
- Fabricated data: clean; test names are written for the test.
- Personal data: clean. Only names said with an official title reach a row (unchanged extractor rule); bronze only.
- Destructive changes: none (`CREATE TABLE IF NOT EXISTS`, upsert).

## Strengths
- Same shape as the existing roll-call writer, so the two bronze loaders read alike.
- The dry run cannot connect (the test blocks `psycopg2`), and the CLI never fetches anything.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The surname merge collapses two same-surname members when only one is in the minutes. Documented as the
  conservative choice; revisit after the hand check.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/2482-…`, `Refs #2482` (slice) |
| Conventional Commits | ✅ | trailer present |
| New Python in `packages/` | ✅ | CLI is `python -m ingestion.meetings.attendance` |
| dbt for transformations | ✅ | bronze landing only; the mart stays for dbt |
| Telemetry and logging | ✅ | loguru |
| Docs | ✅ | `officials-seen-in-meetings.md` |
| Tests | ✅ | 6 new tests |

## Test Coverage
`pytest packages/ingestion/tests/test_attendance_2482.py` 16 passed; a real Postgres round trip (twice, idempotent);
`pytest packages/ingestion/tests` shows the same 30 failures and 22 errors as main in this environment (network or
local-file tests), none in the touched module; `ruff check` clean.

## Verdict
approve. Merge once the required checks are green.
