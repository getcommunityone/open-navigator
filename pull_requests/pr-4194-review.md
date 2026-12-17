---
pr: 4194
branch: docs/4185-bronze-subfolders
title: "docs(dbt): describe bronze and staging-subfolder models and columns"
author: claude (cloud worker 4 of 4 on #4185)
reviewed_at: 2026-12-17
reviewer: coordinator (cloud session), after a column-by-column pass against each model's SQL by a helper agent
verdict: approve-with-nits
---

# PR Review: docs(dbt): describe bronze and staging-subfolder models and columns

## Summary
Adds a yml entry for 18 bronze models (new `_bronze__models.yml`) and model and column descriptions for 28 staging-subfolder and bronze models, adding only lines. No SQL, config, tests, `data_type` or constraints change, and the one contract-enforced model touched only gained
description text, so nothing rebuilds. `dbt parse` passes. Approve with one nit.

## Scope of Change
- Files changed: 13 (+634 in existing files, +new 18-model bronze file / -0) plus this review file
- Areas touched: dbt_project (yml docs only)
- Commits: 29c6d21 docs(dbt): describe bronze and staging-subfolder models and columns
- Range reviewed: `origin/main..docs/4185-bronze-subfolders`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | read before merge; this change touches none of their inputs |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. Descriptions serve no numbers; the one size mentioned (about 24.5M contribution rows) is copied from the model's own SQL comment.
- Personal data: clean. Examples are titles, categories and codes, no people's names; private-owner and contributor models say private people stay in the matching pipeline.
- Destructive data changes: clean.

## Strengths
- Column lists were checked against each model's final SELECT and the bronze loader DDL for pass-through columns.
- Codes the repo doesn't decode are described as undocumented rather than guessed.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- Some free-text AI fields (for example `leg_type`, `stance`) list example values from the prompt; they are examples, not enforced values, and the text says so.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `docs/4185-bronze-subfolders`; `Refs #4185` (one part of a shared issue) |
| Conventional Commits | Yes | `docs(dbt): …` with co-author trailer |
| No fabricated data | Yes | n/a |
| dbt for transformations | n/a | no SQL change |
| Naming / Keys / Calendar years | n/a | no SQL column added |
| Docs | Yes | dbt docs are the deliverable |
| Tests | n/a | no behaviour change; no tests added or removed |

## Test Coverage
`dbt parse` run locally with an offline profile: passes. No warehouse here, so `dbt ls --select <model>+` against the
database was not run; no node's SQL or config changed.

## Verdict
approve-with-nits
