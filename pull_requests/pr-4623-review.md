---
pr: 4623
branch: feat/4577-weekly-coming-up-time-room
title: "feat(editions): Our Town Weekly's Coming up lines carry the meeting's start time and room"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: coordinator
verdict: approve-with-nits
head_sha: 550dbf066
---

# PR Review: Our Town Weekly's Coming up lines carry the meeting's start time and room

## Summary
Upcoming edition lines now carry the agenda's posted `start_time` and `location`. The API serves both fields, and Our Town Weekly shows the time (or "Time not posted") and the room. Other line kinds keep both fields null. Tests cover the API fields and the rendered "5:30 PM · Council Chamber" line. Verdict is approve-with-nits: the local warehouse rebuild did not run because another dbt build held the lock, and `weekly_edition_item` is append-only, so already published lines stay without the new values until a later edition build.

## Scope of Change
- Files changed: 12 (+93 / -18)
- Areas touched: dbt_project, api, web_app, web_docs
- Commits: 550dbf066 feat(editions): show the posted start time and room on weekly Coming up lines
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | not started at review |
| Documentation Build (Docusaurus) | not started at review |
| Backend Tests (Python) | not started at review |
| API Types (OpenAPI -> TypeScript) | not started at review |

Local pytest, vitest, tsc, dbt compile, and ODCS check passed. Merge waits until the required checks are green.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. A missing time is shown as "Time not posted"; no time or room is invented.
- Personal data: clean.
- Destructive data changes: clean. No table drop. The item model stays append-only.

## Strengths
- The columns follow the issue Contract: nullable text, upcoming values trimmed, other branches null.
- The page shows only posted values.
- `dbt ls --select int_weekly_edition__source+` was run before any rebuild.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- Published `weekly_edition_item` rows will not gain `start_time` and `location` until a later build adds the columns and writes new lines. The PR notes that.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Branch `feat/4577-weekly-coming-up-time-room`; PR closes #4577 |
| dbt for transformations | yes | Time and room are copied in the dbt models |
| Keys | yes | Grain, primary key and foreign keys unchanged |
| Docs | yes | `weekly-edition-design.md` names the two columns |
| Tests | yes | API test and ThisWeek render test |

## Test Coverage
- `tests/test_api_editions.py`: upcoming line returns the two fields; other kinds return null.
- `ThisWeek.test.tsx`: renders `5:30 PM · Council Chamber`.
- Local dbt run of `int_weekly_edition__source` did not start (warehouse lock).

## Verdict
approve-with-nits. Merge when Frontend Build, Documentation Build, Backend Tests, and API Types are green on the latest commit.
