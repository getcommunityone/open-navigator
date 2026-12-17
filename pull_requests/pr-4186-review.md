---
pr: 4186
branch: docs/4185-intermediate-1
title: "docs(dbt): describe columns of 44 intermediate models (#4185, part 1)"
author: jcbowyer (cloud worker 3 session)
reviewed_at: 2026-12-17
reviewer: coordinator, with a scripted structural check of every changed yml entry
verdict: approve
---

# PR Review: docs(dbt): describe columns of 44 intermediate models (#4185, part 1)

## Summary
Adds model descriptions and full, described column lists to 44 intermediate dbt models, and the
`int_local_legislation__mention` entry in the marts local-legislation yml. Only yml description text and column lists
change. A script compared every changed entry with `origin/main`: no model-level key, test, constraint, `data_type` or
config changed, no column was removed, new columns carry only `name` and `description`, no model with an enforced
contract gained a column, and no description contains Jinja. `dbt parse` passes. Approve.

## Scope of Change
- Files changed: 16 (+826 / -28), all `dbt_project/models/**/*.yml`
- Areas touched: dbt_project (yml only)
- Commits: f3eb1b3 docs(dbt): describe columns of 44 intermediate models
- Range reviewed: `1a2c433..f3eb1b3`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | running at review time; merge waits for green |
| PR conventions | running at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean (no api/ or web_app/ change; no numbers presented as data).
- Personal data: clean. No real people's names; descriptions of comment and speaker columns say they are private where they are.
- Destructive data changes: clean. No SQL, so nothing rebuilds.

## Strengths
- Passthrough columns were traced through `select *` and CTEs to their upstream SQL; wording reuses upstream yml.
- Descriptions that disagreed with the SQL were corrected rather than copied.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `int_events_localview_enriched`: the SQL comment says `jurisdiction_name` falls back to the scraped place name, but
  the code does not; the yml now describes what the code does. The stale SQL comment is out of scope here (no SQL edits).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `docs/4185-intermediate-1`; `Refs #4185` (one part of a shared issue) |
| Conventional Commits | Pass | co-author trailer present |
| No fabricated data | Pass | |
| New Python in packages/ | N/A | |
| dbt for transformations | Pass | no SQL change |
| Naming / Keys / Calendar years | N/A | no model or column change |
| Docs | Pass | the yml descriptions are the docs |
| Tests | N/A | docs-only; no tests added or removed |

## Test Coverage
`dbt parse` run locally (offline profile) with no errors. Warehouse not reachable from this session, so `dbt ls`
downstream checks don't apply; no model SQL changed.

## Verdict
approve
