---
pr: 4196
branch: docs/4185-intermediate-3
title: "docs(dbt): add yml entries for 38 undocumented intermediate models (#4185, part 3)"
author: jcbowyer (cloud worker 3 session)
reviewed_at: 2026-12-17
reviewer: coordinator, with a scripted structural check and spot checks of column lists against the SQL
head_sha: 2f004ba
verdict: approve
---

# PR Review: docs(dbt): add yml entries for 38 undocumented intermediate models (#4185, part 3)

## Summary
Adds 38 new model entries to `dbt_project/models/intermediate/_intermediate.yml` for intermediate models that had no
yml entry. Each has a model description (grain, purpose, sources) and every output column with a description (420
columns). A script confirmed each entry holds only `name`, `description` and `columns` (name + description): no
tests, `data_type`, constraints or config, no existing entry changed, no Jinja in text. Column lists were spot-checked
against the final SELECT (`int_recorded_meeting`, `int_meeting_speaker__heat`, `int_organizations__clustered`) and
match. `dbt parse` passes. Approve.

## Scope of Change
- Files changed: 1 (+1247 / -0), `dbt_project/models/intermediate/_intermediate.yml`
- Areas touched: dbt_project (yml only)
- Commits: b23399e docs(dbt): add yml entries for 38 undocumented intermediate models; 2f004ba bot review
- Range reviewed: `33de07a..2f004ba`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | running at review time; merge waits for green |
| PR conventions | running at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean (no api/ or web_app/ change).
- Personal data: clean. No real people's names; comment text and private speakers' name columns are described as private.
- Destructive data changes: clean. No SQL change, nothing rebuilds.

## Strengths
- `select *` columns in the `*__clustered` models were resolved from the `*__unioned` SQL, not guessed.
- Undocumented bronze passthroughs say "meaning not documented upstream" rather than inventing one.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `int_events_localview` joins `intermediate.int_localview_youtube_video_channels` by schema name. That table is written
  by Python ingestion (`packages/ingestion/src/ingestion/localview/channel_map.py`), not by dbt, so it isn't a `ref()`;
  declaring it as a dbt source would make the dependency visible. Out of scope (no SQL edits).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `docs/4185-intermediate-3`; `Refs #4185` (one part of a shared issue) |
| Conventional Commits | Pass | co-author trailer present |
| No fabricated data | Pass | |
| dbt for transformations | Pass | no SQL change |
| Naming / Keys / Calendar years | N/A | no model or column change |
| Docs | Pass | the yml descriptions are the docs |
| Tests | N/A | docs-only; none added or removed |

## Test Coverage
`dbt parse` run locally (offline profile) with no errors. Warehouse not reachable from this session; no model SQL changed.

## Verdict
approve
