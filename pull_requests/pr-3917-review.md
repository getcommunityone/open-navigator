---
pr: 3917
branch: feat/2375-book-health-appointment
title: "feat(web_app): Book a health appointment by ZIP at the end of the health story"
author: cloud worker 3 (Claude Code)
reviewed_at: 2026-12-16
reviewer: frontend-specialist subagent (read-only) and coordinator
verdict: approve
---

# PR Review: feat(web_app): Book a health appointment by ZIP at the end of the health story

## Summary
Adds "Book a health appointment" under the Access to health care story's next steps: a ZIP form that lists the 3
nearest health centers from the merged `GET /api/health-centers/nearby` route, each with distance, address, phone and
the existing Call / Send to someone actions. The reviewer found no blocking or should-fix issue. Its one privacy nit
(uvicorn's access log records `?zip=`) was real and is fixed in 6f39bfe: the access-log filter now masks `zip=`, `lat=`,
`lon=` and `address=` values, with a test. Approve.

## Scope of Change
- Files: web_app (component, helpers, client, TopicStory wiring, test), packages/core-lib (`redact.py` + test), web_docs (`take-action.md`)
- Commits: d68e246 feat(web_app): Book a health appointment by ZIP at the end of the health story; 6f39bfe fix(core-lib): mask a reader's ZIP and point in the API access log
- Range reviewed: `origin/main...feat/2375-book-health-appointment`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | read on the PR head before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. Distances and listings come from the route; empty, unavailable and error states say so in words; fixtures stay in the test.
- Personal data: clean after 6f39bfe. The ZIP is in component state only (not URL, storage or analytics); the route keeps it off spans; the access log now masks it.
- Destructive data changes: none.

## Strengths
- Withheld (domestic violence) addresses never render; test covers it.
- Simple: one field, one button, three results.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None open. Fixed: access-log ZIP masking (verified by `packages/core-lib/tests/test_redact.py`).
### 🔵 Nits / suggestions (Minor)
- `redact.py` and `test_redact.py` were not `ruff format`-clean before this PR either; left as they were to keep the diff small.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `feat/2375-…`, `Refs #2375` (a slice) |
| Conventional Commits | Yes | co-author trailer present |
| No fabricated data | Yes | see scan |
| Privacy (Our users' data) | Yes | ZIP not stored, logged or tracked |
| Shared libraries | Yes | core-lib `test_redact.py` 7 passed; repo-root dependents run in CI Backend Tests |
| Docs | Yes | `take-action.md` |
| Tests | Yes | 6 frontend + 1 new redaction test |

## Test Coverage
`npx vitest run src/components/actions/BookHealthAppointment.test.tsx` (6 passed), `src/pages` (66 passed), `npx tsc --noEmit`,
eslint on touched files; `pytest packages/core-lib/tests/test_redact.py` (7 passed). Repo-root redaction tests could not
collect in this container's env; CI Backend Tests covers them.

## Verdict
approve
