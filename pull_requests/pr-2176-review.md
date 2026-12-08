---
pr: 2176
branch: fix/1354-canonical-city-scope
title: "fix(topics): scope.city carries the government's canonical name"
author: claude (agent session)
reviewed_at: 2026-12-07
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: fix(topics): scope.city carries the government's canonical name

## Summary
This finishes #1354 per the owner's 2026-12-06 decision. At city scope, the timeline and yoy endpoints resolve `scope.city` to the government's name in `public.jurisdictions` (`display_name`, else `name`), matched by the filter's own whole-name rule within the state. So the label the API returns names the same government the rows are filtered to. An unknown city is echoed, never invented. It costs one small query at city scope only, traced with a span. Real-Postgres and mocked tests cover the cases. The on-screen label doesn't use the response yet (#2175).

## Scope of Change
- Files changed: 7 (+130 / -4)
- Areas touched: api / tests / web_docs
- Commits: 0112a48 fix(topics): scope.city carries the government's canonical name (#1354); cfa0c68 fix(topics): canonical city name reads display_name, as the API does for UI (#1354)
- Range reviewed: `origin/main..cfa0c68`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data: clean (the name comes from `public.jurisdictions`; no match → echo, not a guess). Personal data: clean (government names only). Destructive data changes: none. The seed change is a synthetic test table.

## Strengths
- It reads the governed `public` layer, not bronze or gold (AGENTS.md).
- The lookup reuses `place_name_sql` + `normalize_place_name`, so the label and the filter cannot disagree on which government a city means.
- It returns `display_name` (schema: "used by the API for search + UI") with a `name` fallback. The seed leaves `display_name` NULL, so the fallback is exercised.
- No query at state or national scope; it has an OTel span per api/CLAUDE.md.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The story label is built from the URL (`StoryScreenView.tsx`), so readers won't see the canonical name until #2175 lands. The API contract part of #1354 is done here.
- `ruff check` on the touched files reports 3 fixable findings (I001/PLW1510). The same 3 exist on `main` (checked against `origin/main` copies), so none come from this PR.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1354-…`, `Closes #1354` |
| Conventional Commits | Yes | Co-author trailers present |
| No fabricated data | Yes | |
| Naming | Yes | `state_code` used |
| Scope label matches filter | Yes (API) | Same match rule as the filter; on-screen label is #2175 |
| Docs | Yes | `story-charts-timeline-dumbbell.md` |
| Telemetry and logging | Yes | `topic-scope-canonical-city` span |
| Tests | Yes | db tests (16, real Postgres) + mocked route tests; would fail before |
| Shared libraries | n/a | Reuses `core_lib.text`, no change to it |

## Test Coverage
- Full suite with `REQUIRE_DB_TESTS=1`: 4612 passed, 94 skipped.
- After the `display_name` commit: touched test files 48 passed, 2 skipped (they need the local warehouse).
- Not run against the real warehouse.

## Verdict
approve-with-nits. Merge once the required CI is green.
