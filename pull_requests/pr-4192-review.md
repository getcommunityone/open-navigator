---
pr: 4192
branch: docs/4185-marts-m-z-1
title: "docs(dbt): describe every column of the m-z marts models"
author: claude (cloud worker 2 of 4)
reviewed_at: 2026-12-17
reviewer: coordinator (verified each helper's output against the compiled SQL)
head_sha: 596ae15f25610298168dada0d80c83067bb267a4
verdict: approve
---

# PR Review: docs(dbt): describe every column of the m-z marts models

## Summary
The PR adds column descriptions to 37 marts models (m–z) and adds yml entries for two models that had none
(`organizations_nonprofits`, `serving_grant`). It lists the 49 missing columns of the three `serving_mdm_*` models
and rewrites five vague descriptions. It changes only `description:` text, plus new `- name:` entries that carry only
a description. A diff scan found no removed line other than the five rewritten descriptions, and no added
`data_type`, constraint, test or config key. `dbt parse` passes. I checked the compiled SQL against the yml: every
column the 144 m–z marts models output now has a description. Verdict: approve.

## Scope of Change
- Files changed: 25 (+579 / -5), all `dbt_project/models/marts/*.yml`, plus this review file
- Areas touched: dbt_project (yml docs only)
- Commits: 596ae15 docs(dbt): describe every column of the m-z marts models
- Range reviewed: `origin/main..docs/4185-marts-m-z-1`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | see PR checks (no frontend change) |
| Documentation Build | see PR checks |
| Backend Tests | see PR checks (no backend change) |
| API Types | see PR checks |
| PR conventions | see PR checks (`Refs #4185`) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean (grep for password, token, key and secret in added lines found nothing).
- Fabricated data in a served path: clean. The descriptions quote no figures. Where a column is null or
  always-constant today, the description says so.
- Personal data: clean. No real person is named. Description text only.
- Destructive or bulky data changes: none.

## Strengths
- Each description comes from the SQL and the upstream yml or loader code. Where the code can't tell the meaning
  (IRS BMF codes, NCCS geocoder fields), the description says what is known instead of guessing.
- The descriptions call out misleading names: `mdm_bridge_address_county.county_name` holds a FIPS code, and
  `question_instance.occurred_at` holds the extraction time for local decisions.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None in this diff. Two real defects in the SQL, found while documenting, are filed as their own issues: #4190
(the `mdm_bridge_person_address` join can never match) and #4191 (`question_instance.occurred_at` semantics).
### 🔵 Nits / suggestions (Minor)
- `news_item.source` lists today's two loader values. No accepted-values test pins that list, so it can go stale
  when a loader is added.
- The header comment in `organizations_nonprofits.sql` says the county is picked by land area, but the code uses
  the largest address share. The yml describes what the code does. Fixing the comment is a SQL edit and out of scope
  here.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `docs/4185-…`; `Refs #4185` (one of 4 worker PRs on a shared issue) |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Yes | |
| New Python in `packages/` | n/a | |
| dbt for transformations | n/a | No SQL change |
| Naming | n/a | |
| Keys | Unchanged | No constraint edits |
| Docs | Yes | The dbt yml is the governed doc for this change |
| Tests | n/a | Docs only. No tests added or removed, as #4185 requires |

## Test Coverage
I ran `dbt parse` (passes) and `dbt compile` against an empty local Postgres, so the warehouse was not reachable.
Then I compared each model's compiled output columns (sqlglot, with `select *` expanded) against its yml: no column
is missing and no description is empty for the 144 m–z marts models. `dbt ls --select <model>+` isn't needed
because no model changes.

## Verdict
approve
