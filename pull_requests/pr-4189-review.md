---
pr: 4189
branch: docs/4185-staging-2
title: "docs(dbt): describe staging models and columns (_schema_stg n-z)"
author: claude (cloud worker 4 of 4 on #4185)
reviewed_at: 2026-12-17
reviewer: coordinator (cloud session), after a read-through of the diff against each model's SQL by a helper agent
verdict: approve
---

# PR Review: docs(dbt): describe staging models and columns (_schema_stg n-z)

## Summary
Adds model and column descriptions to 12 staging `.yml` files for #4185: 19 models gained descriptions or new column
entries, 6 more were checked and already complete. The diff adds `- name:` and `description:` lines (329 insertions)
and rewrites one model description (1 deletion): `stg_powerbi__ballot_measure` wrongly said "1:1 with bronze", and
its SQL keeps only the newest export per election year, as the new text says. No SQL, config, tests, `data_type` or constraints change, and contract-enforced models
only gained description text, so nothing rebuilds. `dbt parse` passes. Approve.

## Scope of Change
- Files changed: 12 (+329 / -1) plus this review file
- Areas touched: dbt_project (yml docs only)
- Commits: 19d8afd docs(dbt): describe staging models and columns in _schema_stg n-z files
- Range reviewed: `origin/main..docs/4185-staging-2`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | read before merge; this change touches none of their inputs |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean (descriptions only, no numbers served).
- Personal data: clean. Examples in descriptions are titles and categories (Mayor, City Council, NTEE code E32, a platform name), no people's names.
- Destructive data changes: clean (the one deleted line is description text).

## Strengths
- New column entries were checked against each model's final SELECT and the bronze loader DDL for pass-through columns.
- Where the source sets no fixed values, descriptions say "as the source gives it" instead of guessing.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
None.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `docs/4185-staging-2`; `Refs #4185` (one part of a shared issue) |
| Conventional Commits | Yes | `docs(dbt): …` with co-author trailer |
| No fabricated data | Yes | n/a |
| New Python in `packages/` | n/a | |
| dbt for transformations | n/a | no SQL change |
| Naming / Keys / Calendar years | n/a | no model or column added to SQL |
| Docs | Yes | dbt docs are the deliverable |
| Tests | n/a | no behaviour change; no tests added or removed |

## Test Coverage
`dbt parse` run locally with an offline profile: passes. No warehouse here, so `dbt ls --select <model>+` against the
database was not run; it isn't needed since no node's SQL or config changed.

## Verdict
approve
