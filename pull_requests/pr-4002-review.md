---
pr: 4002
branch: feat/2183-openstates-monthly-source
title: "feat(batch-jobs): OpenStates monthly refresh source on the batch jobs page"
author: jcbowyer (cloud worker 5)
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 5)
verdict: approve-with-nits
---

# PR Review: feat(batch-jobs): OpenStates monthly refresh source on the batch jobs page

## Summary
Registers `openstates_monthly` as a batch-jobs data source whose fixed argv runs the side-by-side restore from #3955
with `--month current`, adds `dump_month` (from the database name in use) to the sources API, and shows it on the
panel. The existing gates (launch switch, local warehouse, disk, one at a time) apply unchanged. Tests cover the new
month resolution, the month parsing and the listed source with its argv. Approve with one nit.

## Scope of Change
- Files changed: 12 ( 12 files changed, 134 insertions(+), 6 deletions(-))
- Areas touched: api, packages, web_app, web_docs, tests
- Commits: 5a55f42da feat(batch-jobs): OpenStates monthly refresh source on the batch jobs page
- Range reviewed: `2edbf72d5..5a55f42da`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | read from the PR before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean (test URLs use a dummy `u:p` password). Fabricated data: clean; an unknown month is null, never
  guessed. Personal data: clean. Destructive data changes: clean; the restore never drops a database, and the test
  asserts no "drop" in the argv.

## Strengths
- The argv stays a registry constant (#2144); the request supplies only the key.
- `dump_month` is derived from a real value and is null otherwise.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The bill count shown is `bronze_bills_openstates`, which only changes after "OpenStates bills" runs on the new
  copy; the doc says so. A count from the restored database itself could come later with the schedule slice.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | `Refs #2183` (slice) |
| Conventional Commits | yes | |
| No fabricated data | yes | |
| New Python in packages/ | yes | restore logic stays in `ingestion.openstates.restore` |
| Docs | yes | `openstates-monthly-refresh.md` updated |
| Telemetry and logging | yes | loguru in the package; route unchanged otherwise |
| Tests | yes | each new behaviour has a test |
| Shared libraries | yes | ingestion restore tests and the API source tests run |

## Test Coverage
pytest 47 passed; vitest 5 passed; tsc clean; ruff adds no findings in touched files.

## Verdict
approve-with-nits; merge when the required checks are green.
