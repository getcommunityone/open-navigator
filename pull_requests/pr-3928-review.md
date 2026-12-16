---
pr: 3928
branch: feat/1918-recorded-coverage-by-county
title: "feat(dbt): recorded coverage per county and its API route"
author: cloud worker 3 (Claude Code)
reviewed_at: 2026-12-16
reviewer: data-dbt-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(dbt): recorded coverage per county and its API route

## Summary
First slice of #1918: the served dbt model `recorded_meeting_county` (one row per county_geoid, PK county_geoid, FK to
jurisdictions) built from `recorded_meeting_year` and `place_county`, and `GET /api/coverage/recorded-meetings/by-county`.
The reviewer checked the SQL against its inputs and found no blocking issue; its should-fix (a schema comment naming a
docs page that doesn't exist) is fixed, and `state_code` now carries a not_null constraint. `dbt parse` could not run
here (dbt hub blocked), so the PR is held with `hold: dbt rebuild` for the owner's build. Approve with nits.

## Scope of Change
- Areas: dbt_project (model, schema, publish macro), packages/hosting (Neon allow-list), api (route), tests, web_docs
- Range reviewed: `origin/main...feat/1918-recorded-coverage-by-county`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | read on the PR head |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data: clean (counts only from the warehouse; missing table → `available: false`). Personal data: none (governments and counts). Destructive: none.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None open. Fixed: schema comment now points at `web_docs/docs/guides/data-stories.md`.
### 🔵 Nits / suggestions (Minor)
- `api/routes/recorded_coverage.py` BY_COUNTY_SQL: `meetings > 0` repeats the model's `having`; harmless.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `Refs #1918` (slice); contract posted on the issue |
| dbt for transformations | Yes | aggregation in dbt; API only selects |
| Naming | Yes | `state_code` and `state`; no dim/fact |
| Keys | Yes | PK `county_geoid`, FK `county_jurisdiction_id` → jurisdictions |
| Docs | Yes | `data-stories.md` |
| Telemetry | Yes | span `coverage.recorded-meetings.by-county` |
| Tests | Yes | 4 route tests (fixture-backed) |

## Test Coverage
`pytest tests/test_api_recorded_coverage_by_county_1918.py` 4 passed; ruff clean. Not run: `dbt parse/build` (no dbt hub
access, no warehouse). Needs the owner's `dbt build --select recorded_meeting_county+` and publish.

## Verdict
approve-with-nits; do not merge until the owner's dbt rebuild (label `hold: dbt rebuild`).
