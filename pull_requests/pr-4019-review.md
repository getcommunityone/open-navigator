---
pr: 4019
branch: feat/3136-hospital-ed-time-mart
title: "feat(dbt): hospital_ed_time mart for typical ER visit time per hospital"
author: jcbowyer (cloud worker 5)
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 5)
verdict: approve-with-nits
---

# PR Review: feat(dbt): hospital_ed_time mart for typical ER visit time per hospital

## Summary
Updated after merging main (where `care_location` landed) and adding `care_location_id`.
Adds a staging view and a contracted `hospital_ed_time` mart over the CMS OP-18b/OP-18c bronze rows, published to
`public`. Only reported figures are kept, so no hospital shows a made-up 0, and every row carries its period and
source. The composite PK matches the issue's contract; the FK to `hospital` waits for that mart, as the issue allows.
The compiled SQL behaves as intended on fixtures. Approve with nits; merge waits on the owner's rebuild.

## Scope of Change
- Files changed: 8 ( 8 files changed, 352 insertions(+), 3 deletions(-))
- Areas touched: dbt_project, web_docs
- Commits:
- 9470134 chore(dbt): regenerate the public API data product
- 85754fa refactor(dbt): list hospital_ed_time on its own line in the served list
- d014fd2 feat(dbt): hospital_ed_time mart for typical ER visit time per hospital
- Range reviewed: `2edbf72d5..947013475`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | see the PR's checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data: clean; "Not Available" rows are dropped, never 0. Personal data: clean (hospitals
  are organizations). Destructive data changes: clean.

## Strengths
- Keeps the period on every row, so the site can't present the figure as live.
- `care_location_id` links each row to its Care Locations hospital point only on a single, place-agreeing match
  (checked on fixtures: an address match across ZIP+4 and abbreviations; an ambiguous name left null).

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `release_date` from bronze isn't carried to the mart; `fetched_at` and `dataset_id` cover freshness and
  provenance, but the release date could help the ⓘ text later.
- #4016 touches the same generated data product file; whichever merges second regenerates it.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | `Refs #3136` |
| Conventional Commits | yes | |
| No fabricated data | yes | |
| dbt for transformations | yes | bronze → staging → mart |
| Naming | yes | `state_code` and `state` both present |
| Keys | yes | composite PK declared; FK to `hospital` once it exists (issue's contract) |
| Calendar years | n/a | real dates |
| Docs | yes | health wait-times page |
| Tests | yes | schema tests; compiled SQL run on fixtures |

## Test Coverage
dbt parse/compile; compiled SQL on local Postgres fixtures; `models.odcs --check`.

## Verdict
approve-with-nits; hold for the owner's dbt rebuild.
