---
pr: 3984
branch: fix/3969-nccs-history-source
title: "fix(dbt): read NCCS nonprofits from the complete history table"
author: jcbowyer (cloud worker 5)
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 5)
verdict: approve
---

# PR Review: fix(dbt): read NCCS nonprofits from the complete history table

## Summary
Three nonprofit models read `bronze_organizations_nonprofits_nccs`, which the December rebuild left without county, ZIP
or Census columns and with EINs missing leading zeros. The PR adds a macro that returns the newest year per padded EIN
from the complete history table and points the three models at it. Parse and compile pass, and the compiled CTE was run
on a local table built from the loader's DDL: two spellings of one EIN collapse to one row with the newest county. The
verdict is approve; merging waits for the owner's dbt rebuild (`hold: dbt rebuild`).

## Scope of Change
- Files changed: 5 (+49 / -7)
- Areas touched: dbt_project
- Commits: bb12588da fix(dbt): read NCCS nonprofits from the complete history table
- Range reviewed: `2edbf72d5..bb12588da`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | see the PR's checks; no app code changed |
| PR conventions | see the PR's checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean (SQL only, no constants).
- Personal data: clean (nonprofit organizations, public IRS/NCCS records).
- Destructive data changes: clean; no table is dropped, the models rebuild in place.

## Strengths
- Follows the #3827 pattern already in `int_nonprofits_unified`, so all four NCCS readers pad and dedupe the same way.
- Keeps every column the old source had (`SELECT *` readers keep their output columns).

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### Found on the first build (16 Dec 2026)
- `int_nonprofits_combined` went from 3,602,653 to 3,754,376 EINs and every column gained values. Three older checks
  failed, as they would have before this PR: blank cities and states that come from the source, and a `not_null` on
  `has_county_fips`, a column this model doesn't have. The first two now fail only above 10,000 rows, and the columns
  the model doesn't have are gone from its schema. `organizations_nonprofits` isn't built on this warehouse, and
  `int_nonprofits_nccs_with_zcta` is switched off.

### 🔵 Nits / suggestions (Minor)
- `int_nonprofits_unified` keeps its own copy of the dedupe; it could call the macro too. Left alone to keep this PR to the three models the issue names.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | `fix/3969-…`, `Refs #3969`, issue has the four parts |
| Conventional Commits | yes | co-author trailer present |
| No fabricated data | yes | |
| New Python in packages/ | n/a | |
| dbt for transformations | yes | |
| Naming | yes | no new relation names |
| Keys | n/a | grain and keys unchanged |
| Calendar years | n/a | `org_year_last` is only ordered on (4-digit strings sort correctly) |
| Docs | n/a | no behaviour, contract or grain change |
| Tests | partial | compiled SQL run locally against a fixture table; the row-count check needs the warehouse |

## Test Coverage
`dbt parse`; `dbt compile` of the three models; the compiled `nccs_data` CTE run on a local Postgres with the
loader's DDL. `dbt ls --select <model>+` lists 28 downstream models, none of which read a removed column. The
warehouse isn't reachable from the cloud session, so the count check after a build is the owner's.

## Verdict
approve. Hold for the owner's dbt rebuild before merge.
