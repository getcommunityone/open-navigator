---
pr: 3796
branch: fix/1992-preferred-analysis-filter
title: "fix(dbt): keep only preferred analyses in data center meeting position and public comment"
author: claude (cloud worker 10)
reviewed_at: 2026-12-15
reviewer: coordinator (small dbt diff, read against the rubric, AGENTS.md and CLAUDE.md)
verdict: approve-with-nits
---

# PR Review: fix(dbt): keep only preferred analyses in data center meeting position and public comment

## Summary
Filters `data_center_meeting_position.meetings` to the existing `preferred` CTE and `public_comment` to
`int_preferred_event_analysis`, so a superseded analysis of a recording no longer adds a position row (inflating
`meetings_reviewed`) or a second set of comments. Columns, grain and keys are unchanged, as the issue's Contract asks.
Unit tests cover both models. `dbt parse` passes; the unit tests and a rebuild need the local warehouse, so the PR
carries `hold: dbt rebuild` and is not merged by the agent.

## Scope of Change
- Files changed: 5 (dbt models 2, schema yml 2, doc 1)
- Areas touched: dbt_project / web_docs
- Commits: see branch (`fix(dbt): keep only preferred analyses ...`)
- Range reviewed: `a40d6777e..6f04a7c01`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the PR's Checks tab; no dbt job runs in CI |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean (unit-test rows only, in yml).
- Personal data: clean.
- Destructive data changes: none. `public_comment` is a table rebuilt by dbt; rows from superseded analyses drop out on rebuild, by design.

## Strengths
- Reuses the same preferred-analysis rule as `event_decision`, `event_uncontested_item` and `dc_decisions`, so tiles and lists stay in step.
- `int_data_center__public_comment` and `data_center_public_comment` inherit the filter through `public_comment` with no extra code.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `dbt_project/models/marts/public_comment.sql`: `int_preferred_event_analysis` also drops analyses that are not publishable governance analyses (`is_publishable_governance_analysis`). Their comments now leave `public_comment` too, which matches `event_decision`; worth checking the row count before and after on the rebuild (29 models downstream of `public_comment`).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `fix/1992-...`, `Closes #1992` |
| Conventional Commits | ✅ | With co-author trailer |
| No fabricated data | ✅ | |
| New Python in packages/ | n/a | |
| dbt for transformations | ✅ | |
| Naming | ✅ | No column changes |
| Keys | ✅ | Unchanged |
| Calendar years | n/a | |
| Docs | ✅ | `data-center-who-spoke-up.md` updated |
| Tests | ✅ | Existing test now expects no row for the superseded meeting; new public_comment test |

## Test Coverage
`dbt parse` (dbt-core 1.10) passes. `dbt ls --select data_center_meeting_position+` and `public_comment+` were read
from the parsed manifest (no warehouse needed). Not run here, no Postgres: `dbt test --select test_type:unit` for both
models and the rebuild.

## Verdict
approve-with-nits. Held for the owner under `hold: dbt rebuild`: run the two models' unit tests and rebuild
`public_comment+ data_center_meeting_position+` before merging.
