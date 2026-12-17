---
pr: 4175
branch: feat/2767-saved-page-matches
title: "feat(ingestion): show the places a saved directory page names after a save"
author: jcbowyer (opened by cloud worker 2)
reviewed_at: 2026-12-17
reviewer: python-packages-specialist subagent and coordinator
verdict: approve-with-nits
---

# PR Review: feat(ingestion): show the places a saved directory page names after a save

## Summary

After a person saves a directory page, the submit answer lists the cities, towns and counties the page's links name.
The match is a Python mirror of `int_state_directory_jurisdiction_url.sql`, and the queue shows the places under the
link count. The reviewer checked the mirror against the SQL: the link filters, the kind hints, the type mapping, the
unambiguity rule, the save safety (the save commits before the match, and a failed match only drops the summary) and
the link safety. One Should-fix and one Nit were fixed here. Verdict: approve-with-nits.

## Scope of Change

- Areas touched: packages/ingestion, api, web_app, web_docs, tests.
- Commits: the feature commit, plus review fixes together with this file.
- Range reviewed: `origin/main...HEAD`.

## CI Status

| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | read on the head commit before merge |
| PR conventions | read on the head commit |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data: clean. The places come from `jurisdictions` and the saved page. With no match, the page says so,
  and a null summary shows nothing.
- Personal data: clean. These are public directory pages and public governments. Nothing about the person is logged.
- Destructive data changes: none. `bronze_saved_page_task` is unchanged.

## Strengths

- A failed match can't undo a save, and the rollback is suppressed and the connection closed.
- Links are shown only when they are http(s).

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

- Fixed in `SavePageQueue.tsx`: `show()` invalidates the queue after a save, and the refetched `GET /tasks/{id}`
  carries no `matched_places`, so the summary vanished at once. The page now keeps the save's answer in state
  (`placesFor`, cleared on move or reopen), with a unit test in `savePageQueue.test.ts`.

### 🔵 Nits / suggestions (Minor)

- Fixed: the jurisdiction-side key used `normalize_name`, which strips "township". dbt's `jur` CTE doesn't, so
  "Afton Township" keyed differently. `_key` now mirrors the `jur` CTE, and a test covers it.
- Left as is: Python strips the anchor before checking its length, while dbt checks the raw anchor. An empty host
  passes Python's social check where dbt's `!~` on null drops the row. Both edge cases are tiny, and the warehouse
  match stays the authority.
- Left as is: `_PLACES_SQL` has no statement timeout. A state has at most a few thousand rows, on an indexed column.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/2767-…`, `Refs #2767` (the owner's queue build is still open) |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| New Python in `packages/` | ✅ | `ingestion.state_directories.saved_page_matches` |
| dbt for transformations | ✅ | A one-page preview mirror; the dbt model stays the source of record (as `names.py` already mirrors it) |
| Docs | ✅ | `google-website-lookup.md`, fifth slice |
| Telemetry and logging | ✅ | Span attribute `save_page.places_matched`; loguru logs the error type only |
| Tests | ✅ | 5 matcher tests, 2 API tests, UI and helper tests |
| Shared libraries | ✅ | The ingestion links tests ran too |

## Test Coverage

Run locally: the matcher and API tests (13 passed), `test_state_directories_links.py`, vitest for the queue
(10 passed), `tsc --noEmit` and `ruff check`.

## Verdict

approve-with-nits. Merge when the required checks are green.
