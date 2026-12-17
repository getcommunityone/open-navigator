---
pr: 4193
branch: docs/4185-intermediate-2
title: "docs(dbt): describe columns of 36 intermediate models (#4185, part 2)"
author: jcbowyer (cloud worker 3 session)
reviewed_at: 2026-12-17
reviewer: coordinator, with a scripted structural check of every changed yml entry
head_sha: 27e7ec3aa585bf2a598f693b11fa9a6a6aa89fe2
verdict: approve-with-nits
---

# PR Review: docs(dbt): describe columns of 36 intermediate models (#4185, part 2)

## Summary
Adds model descriptions and full, described column lists to 36 intermediate dbt models in `_intermediate.yml` and
the reference/MDM yml files, and a new entry for `int_grants__source_line`. A script compared every changed entry
with the base: no model-level key, test, constraint, `data_type` or config changed, no column was removed, new
columns carry only `name` and `description`, no contract-enforced model gained a column, no Jinja in text.
`dbt parse` passes and required CI is green. Approve with nits (pre-existing yml/test oddities noted below).

## Scope of Change
- Files changed: 11 (+1098 / -46), all `dbt_project/models/intermediate/*.yml`
- Areas touched: dbt_project (yml only)
- Commits: 9253b42 docs(dbt): describe columns of 36 intermediate models; 27e7ec3 bot review
- Range reviewed: `1a2c433..27e7ec3`

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | success |
| Documentation Build (Docusaurus) | success |
| Backend Tests (Python) | success |
| API Types (OpenAPI -> TypeScript) | success |
| PR conventions (linked issue) | success |
| Docker Build Test | skipped (no Docker change) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean (no api/ or web_app/ change).
- Personal data: clean. No real people's names in descriptions.
- Destructive data changes: clean. No SQL change, nothing rebuilds.

## Strengths
- `select *` passthroughs resolved to real columns (from upstream SQL, macros and the IRS BMF loader DDL).
- Several descriptions that contradicted the SQL were corrected rather than copied.
- Where a bronze column's meaning is undocumented upstream, the text says so instead of guessing.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None in this diff.
### 🔵 Nits / suggestions (Minor)
- Pre-existing, not changed here: `int_events_channels_enriched` lists `full_name_normalized`, which the SQL no longer
  outputs, and a model-level test names `org_id`, which doesn't exist. Left in place because this PR may not remove
  tests or columns.
- Pre-existing: `int_events_channels_enriched.latest_video_date` is tested `not_null` but is NULL for channels with no
  events; `int_events_union.source` accepted_values may be narrower than the labels the `event` mart carries.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `docs/4185-intermediate-2`; `Refs #4185` (one part of a shared issue) |
| Conventional Commits | Pass | co-author trailer present |
| No fabricated data | Pass | |
| dbt for transformations | Pass | no SQL change |
| Naming / Keys / Calendar years | N/A | no model or column change |
| Docs | Pass | the yml descriptions are the docs |
| Tests | N/A | docs-only; none added or removed |

## Test Coverage
`dbt parse` run locally (offline profile) with no errors. Warehouse not reachable from this session; no model SQL changed.

## Verdict
approve-with-nits
