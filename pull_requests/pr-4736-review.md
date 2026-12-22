---
pr: 4736
branch: fix/4735-stamp-school-districts
title: "fix(discover): stamp school districts that have no progress row"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: coordinator (same session that wrote the change; no subagent, to keep a 30-line fix cheap)
verdict: approve-with-nits
---

# PR Review: stamp school districts that have no progress row

## Summary

Discover dropped every progress stamp for the 2,742 school districts that have no row in
`bronze.bronze_jurisdictions_school_districts_scraped`. That made every run read their websites again, and best-first
order put them at the front of the queue. The PR adds school districts to the tables whose row is created on the
first stamp, with each table's own unique key in `ON CONFLICT`. It also leaves `jurisdiction_id` out of the insert
when there is none, because a migration-built school-district table generates that column. The tests cover both
stamps, the update-only path and the township and special-district inserts. Verdict: approve-with-nits.

## Scope of Change

- Files changed: 4 (+98 / -12, not counting this review file)
- Areas touched: packages (scrapers), web_docs
- Commits:
  - `02c6935b4` fix(discover): stamp school districts that have no progress row
  - `d90234dcd` docs(pr-4736): auto-write rubric review [skip review]
  - `e0fe4e134` fix(discover): leave jurisdiction_id out of a stamp insert that has none
- Range reviewed: `071a090ae..e0fe4e134`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pending on the review commit |
| Documentation Build | pending on the review commit |
| Backend Tests | pending on the review commit |
| API Types | pending on the review commit |
| PR conventions | pending on the review commit |

The merge waits for these to be green on the head commit.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean. Gitleaks passed in the pre-commit hook.
- **Fabricated data in a served path:** clean. No `api/` or `web_app/` change. The 2,742 figure is a measured count
  from the local warehouse, written in the issue.
- **Personal data and privacy:** clean. Government progress rows only.
- **Nonprofit and neutral:** not applicable.
- **Destructive or bulky data changes:** clean. Nothing is deleted. Up to 2,742 bronze progress rows are inserted over
  future runs, one per district read, as townships already are.

## Strengths

- It fixes the cause, not the symptom: the stamp now lands, so the restart, freshness and best-first logic from #3693,
  #4108 and #4586 work for school districts as designed.
- The conflict key is per table, so townships and special districts keep `(usps, geoid)`.
- Both stamp paths (`site_checked_at`, `channel_checked_at`) are fixed together.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

- **Fixed on the branch (`e0fe4e134`):** `discover_progress.py`, both inserts.
  - **Problem:** the first commit named `jurisdiction_id` in the insert. Migration
    `packages/hosting/scripts/neon/migrations/009_create_bronze_jurisdictions_scraped.sql` defines that column on the
    school-district table as `GENERATED ALWAYS`, and Postgres accepts no value there, not even NULL.
  - **Verified:** on the local warehouse the column is ordinary (`is_generated = NEVER`). The insert, run inside a
    transaction that was rolled back, succeeded with and without the column.
  - **Fix:** the column is named only when there is a value (special districts). The township test now checks that
    the column is left out.

### 🔵 Nits / suggestions (Minor)

- `int_jurisdictions_scraped_discoveries` unions the school-district table without a filter, so progress-only rows
  (no homepage, `discovery_source` defaulting to `deep_scrape`) will appear there. No model reads that table, and its
  tests (`geoid` not null, `jurisdiction_class` accepted values) still hold.
- Inserted school-district rows get `jurisdiction_id` NULL locally, as townships do. The place query joins on
  `(usps, geoid)`, so Discover doesn't need it.
- `ruff check` reports two findings in `discover_progress.py` (import wrapping at line 103, try/except/pass at line
  408). Both are already on `main`.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #4735 has Problem, Done when, Contract and Read first, plus the Attributes table (OPS / OPS-2.1); filed in Jira as SCRUM-2811. |
| Conventional Commits | ✅ | Typed and scoped, with the co-author trailer. |
| No fabricated data | ✅ | Scan clean. |
| New Python in `packages/` | ✅ | Library change in `packages/scrapers`. |
| dbt for transformations | ✅ | Ingestion bookkeeping only. |
| Naming / Keys / Calendar years | n/a | No model or column changes. |
| Scope label / match evidence | n/a | No UI. |
| Docs | ✅ | `web_docs/docs/development/batch-jobs-discover.md` says which types get a row on their first stamp. |
| Telemetry and logging | ✅ | loguru; the failed-stamp warning is unchanged. |
| Tests | ✅ | The new tests fail on `main` (no school-district insert); the township test was updated for the column change. |
| Shared libraries | ✅ | The six Discover test files and `test_load_missing_county_channels_selection.py`, the only other test importing these stamps, were run. |

## Test Coverage

Run locally, with the worktree's `packages/*/src` on `PYTHONPATH` and the main checkout's venv:

- `pytest` on `test_discover_school_district_stamp_4735`, `test_discover_progress`,
  `test_discover_special_districts_4557`, `test_discover_restart_3693`, `test_discover_resume_4108` and
  `test_discover_speedup_4586`: 86 passed.
- `pytest packages/scrapers/tests/test_load_missing_county_channels_selection.py`: 13 passed.
- `ruff check` on the new test: clean.
- Warehouse, read-only or rolled back: 2,742 of 13,628 school districts have no progress row; the unique index is
  `(geoid)`; the insert works inside a rolled-back transaction.
- Not run: a live Discover batch. The running job picks the fix up when it is restarted.

## Verdict

**approve-with-nits.** The one real problem is fixed on the branch. Merge once the required checks are green on the
head commit.
