---
pr: 4100
branch: feat/2110-ballot-location-bronze
title: "feat(ballot): land ballot-location checks in bronze and build ballot_measure_location"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 3), replacing the automated heuristic review
verdict: approve
---

# PR Review: feat(ballot): land ballot-location checks in bronze and build ballot_measure_location

## Summary
Adds `python -m ingestion.ballot_locations.load_bronze`, which lands the finder and validator JSON files as typed
bronze rows (scope-replaced on reload), and the dbt chain `stg_ballot_location__validation` → `ballot_measure_location`
(one row per state or county whose chosen page passed the bar, PK md5(scope), FK `jurisdiction_id`). An `on-run-start`
macro creates the bronze tables empty so the models build before the first load. Loader tests pass, `dbt parse` passes,
CI is green. Held for the dbt rebuild (`hold: dbt rebuild`): the owner merges after building. Verdict: approve.

## Scope of Change
- Files changed: 9 (+~560 / -2)
- Areas touched: packages (ingestion), dbt_project, web_docs
- Commits: 80f3bd5f2 feat(ballot): land ballot-location checks in bronze and build ballot_measure_location
- Range reviewed: `origin/main...80f3bd5f2`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | success |
| Documentation Build | success |
| Backend Tests | success |
| API Types | success |
| PR conventions | success |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. No numbers are hard-coded; recall comes from the stored per-case rows, and a scope below the bar has no row ("not found", never guessed).
- Personal data: clean. Government pages and public measures only.
- Destructive data changes: the loader deletes only the rows of the scopes it reloads, in its own bronze tables. `data/cache/` is only read. No warehouse table is changed outside dbt and the loader's own tables.

## Strengths
- Typing happens at the ingestion boundary only. Scope parsing, recall and the jurisdiction match are in dbt (CLAUDE.md, dbt for transformations).
- The model's contract is enforced, with a PK and an FK constraint plus relationships, unique and accepted_values tests.
- The loader DDL and the dbt macro DDL match column for column, and the macro says to keep the two in step.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `dbt_project/models/marts/ballot_measure_location.sql`: the county name match covers County, Parish and Borough. Independent cities and Alaska census areas would be left out (they get no row; nothing is guessed). Worth revisiting when county runs start.
- `dbt compile` and `build` weren't run here because there is no warehouse. The rebuild will exercise the FK constraint on `jurisdiction_id`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `feat/2110-…`, `Refs #2110`; the issue has all four parts |
| Conventional Commits | ✅ | Co-author trailer present |
| No fabricated data | ✅ | |
| New Python in `packages/` | ✅ | `python -m ingestion.ballot_locations.load_bronze` |
| dbt for transformations | ✅ | |
| Naming | ✅ | `state_code` and `state`; no `dim_`/`fact_` |
| Keys | ✅ | PK and FK declared (not in `public` yet) |
| Calendar years | ✅ | `election_year` cast to integer in staging |
| Docs | ✅ | `ballot-measure-locations.md` updated |
| Telemetry and logging | ✅ | loguru |
| Tests | ✅ | 6 loader tests; dbt schema tests |
| Shared libraries | ✅ | ingestion ballot_locations tests run (13 passed) |

## Test Coverage
`packages/ingestion/tests/test_ballot_location_load_bronze_2110.py` covers typing, dedupe, evidence kept only with a
match, a bad scope refused, the dry run, and deleting only the loaded scopes. Run locally with the existing validate
tests: 13 passed. `dbt parse` passes. `dbt ls --select stg_ballot_location__validation+` lists the model and 7 tests.
`python -m models.odcs --check` is current.

## Verdict
approve. Merge after the owner's dbt rebuild (held).
