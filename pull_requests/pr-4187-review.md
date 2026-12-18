---
pr: 4187
branch: docs/4185-staging-1
title: "docs(dbt): describe staging models and columns (_schema_stg a-m)"
author: claude (cloud worker 4 of 4 on #4185)
reviewed_at: 2026-12-17
reviewer: coordinator (cloud session), after a read-through of the diff against each model's SQL by a helper agent
verdict: approve
---

# PR Review: docs(dbt): describe staging models and columns (_schema_stg a-m)

## Summary
Adds model and column descriptions to 17 staging `.yml` files for #4185: 25 models gained descriptions or new column
entries, 9 more were checked and already complete. The diff only adds lines (324 insertions, 0 deletions): `- name:`
and `description:` entries. No SQL, config, tests, `data_type` or constraints change, and contract-enforced models
only gained description text, so nothing rebuilds. `dbt parse` passes. Approve.

## Scope of Change
- Files changed: 17 (+324 / -0) plus this review file
- Areas touched: dbt_project (yml docs only)
- Commits: 6e57c7f docs(dbt): describe staging models and columns in _schema_stg a-m files
- Range reviewed: `origin/main..docs/4185-staging-1`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | read before merge; this change touches none of their inputs |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean (descriptions only, no numbers served).
- Personal data: clean. Examples in descriptions are titles and categories (Mayor, Council Member, 501(c)(3)), no people's names.
- Destructive data changes: clean (no deletions).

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
| Issue first | Yes | Branch `docs/4185-staging-1`; `Refs #4185` (one part of a shared issue) |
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
