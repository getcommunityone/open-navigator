---
pr: 4114
branch: feat/237-ordinance-local-legislation
title: "feat(core): the ordinance page and API read local_legislation"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: subagent (general-purpose, read-only) and coordinator (cloud worker 1)
verdict: approve
---

# PR Review: feat(core): the ordinance page and API read local_legislation

## Summary
Moves `GET /api/ordinances/{id}` and the `/ordinances/:ordinanceUid` page from the never-filled `ordinances` marts to
`local_legislation` and `local_legislation_action`, as the owner decided on #237. The reviewer confirmed the columns
and types match the dbt schema, only ordinance items are served, links are http(s)-only and escaped, and tallies are
never made up. It found one blocking gap, fixed here: `local_legislation_action` isn't published, so the whole route
would have answered "not published". Verdict: approve.

## Scope of Change
- Files changed: 8 (+ this review); areas: api, web_app, web_docs
- Commits: 751341110 feat(core): …; 77b0a3158 auto-review (replaced by this file); this commit (review fixes, review file)
- Range reviewed: `3a074bdb9..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | running at review time; local pytest 8 passed, vitest 8 passed, `tsc` clean, API types regenerated |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data: none; a tally shows only when both counts are recorded. Personal data: none (items and meetings only). Destructive changes: none in this PR (the table removal is the held #4113).

## Strengths
- No working link breaks: the old marts never held a row, and the route keeps its path.
- Honest states: unpublished model, unpublished actions, no actions and no text each say so.

## Findings
### 🔴 Blocking (Critical)
- Fixed here: `api/routes/ordinances.py` read both tables in one try, and `public.local_legislation_action` is not in `publish_public_serving`, so every request would have answered `available: false`. The actions query now has its own guard and the response carries `actions_available`; the page says the record isn't published yet instead of "No actions on record". Publishing the table is added to the held #4113 (a dbt macro change). Test: `test_an_unpublished_actions_table_is_reported_not_shown_as_no_actions`.
### 🟡 Should fix (Important, non-blocking)
- Fixed here: Open Publica actions now link to `/meetings/openpublica/{meeting_id}` (a real route; `meeting_id` is the `meeting_openpublica` key).
### 🔵 Nits / suggestions (Minor)
- Merge this before #4113, so the API never reads the retired marts after they are gone (harmless either way: they were never published).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `feat/237-...`, `Refs #237`; contract posted on the issue |
| Conventional Commits | Pass | co-author trailer present |
| No fabricated data | Pass | see scans |
| dbt for transformations | Pass | the API only selects; no SQL logic moved into Python |
| Docs | Pass | `ordinance-schema.md`, Detail API and Detail page |
| Telemetry | Pass | existing `ordinances.detail` span; loguru warnings |
| Tests | Pass | API and page tests rewritten for the new contract |
| Naming, Keys, Calendar years | n/a | no new tables |

## Test Coverage
API: fields and actions, unsettled status, http-only links, 404 for unknown or resolution, unpublished model,
unpublished actions, 503, never reads the old marts. Page: place, dates, tally rule, both meeting links, no-text line,
source wording, empty and unpublished actions, amendment label, 404 and other errors.

## Verdict
approve
