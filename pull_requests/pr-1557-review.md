---
pr: 1557
branch: fix/1556-failure-grid-event-id
title: "fix(batch): failure grid returns 500 for analysis stages (integer event_id)"
author: johncbowyer
reviewed_at: 2026-11-29
reviewer: subagent (api-specialist) and coordinator
verdict: approve-with-nits
---

# PR Review: fix(batch): failure grid returns 500 for analysis stages (integer event_id)

## Summary
`GET /api/batch-jobs/failure-grid` returned HTTP 500 because `bronze.bronze_event_youtube.event_id` comes back as an integer while `FailureGridRow.event_id` is a `str`, so every row failed response validation. The PR casts `y.event_id::text` in SQL and coerces the value with `str()` in Python, keeping `""` for null. It also adds a regression test that needs no database. Against the local warehouse, every grid stage now builds a valid `FailureGridResponse`. The fix is minimal and correct. The verdict is approve-with-nits; the nits are about test robustness only.

## Scope of Change
- Files changed: 2 (+43 / -2)
- Areas touched: api, tests
- Commits: f8a7ed39 fix(batch): serialize failure-grid event_id as a string so the grid stops returning 500
- Range reviewed: `2c4320bb..f8a7ed39`

## CI Status
| Check | Status |
|---|---|
| PR conventions | ✅ success |
| CI - Build & Test (Frontend Build, Documentation Build, Backend Tests, API Types) | ⏳ in progress at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. The only literal values are test-fixture values in `tests/`.
- Personal data / privacy: clean.
- Destructive or bulky data changes: clean.

## Strengths
- The cast happens at both layers: SQL `::text`, plus a `None`-aware `str()` in Python. This also fixes a latent bug where an `event_id` of `0` mapped to `""`.
- The new test runs in CI without `TEST_PG_DSN`. The existing DB fixture declared `event_id text`, which hid this bug.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `tests/test_failure_grid_800.py:170`: the test checks against a local `Row` model that mirrors `FailureGridRow` instead of the real model, so the two can drift. Verified by reading the test. Importing `api.routes.batch_jobs` would pull in the whole router, which is why the test avoids it. Acceptable as is.
- `tests/test_failure_grid_800.py:163`: monkeypatching `_scope_params` depends on its three-value return. The DB fixture in the same file already uses this pattern.
- The fake cursor ignores the SQL, so the `::text` cast itself is untested. The Python coercion is the guard the test covers. Verified: with the old `r[11] or ""` the row would carry int `4242`, and `== "4242"` would fail.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `fix/1556-…`, `Closes #1556`, and the issue has all four parts |
| Conventional Commits | ✅ | Has the co-author trailer |
| No fabricated data | ✅ | |
| New Python in `packages/` | n/a | Edits the existing `api/` module |
| dbt for transformations | ✅ | A type cast only; no transformation logic |
| Naming / Keys / Calendar years | n/a | |
| Scope label / match evidence | n/a | No UI change |
| Docs | ✅ | No behaviour or contract change; the response shape is the same |
| Telemetry and logging | n/a | |
| Tests | ✅ | The regression test would have failed before the fix |
| Shared libraries | n/a | No `packages/` change |

## Test Coverage
- `pytest tests/test_failure_grid_800.py tests/test_failure_reasons_792.py`: 45 passed, 5 skipped (the DB tests need `TEST_PG_DSN`).
- `ruff check` on the changed files: 62 findings, the same count as `origin/main`. All are pre-existing `UP035`-style findings; the PR adds none.
- Live check against the local warehouse with `FailureGridResponse(**failure_grid(...))` for cohort `data_centers`: videos 1,122 · transcripts 1,122 · analyses_light 3,280 · reports_light 5,788 · analyses_full 1,243 · reports_full 2,959. All valid.

## Verdict
approve-with-nits. Merge once the required CI checks are green on the head commit.
