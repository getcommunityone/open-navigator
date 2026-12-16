---
pr: 3909
branch: feat/2945-free-medicine-panel
title: "feat(web_app): free medicine panel on the Access to health care story"
author: cloud worker 3 (Claude Code)
reviewed_at: 2026-12-16
reviewer: frontend-specialist subagent (read-only) and coordinator
verdict: approve
---

# PR Review: feat(web_app): free medicine panel on the Access to health care story

## Summary
Adds a Free medicine block to the Access to health care story's "What you can do" screen, reading the merged
`GET /api/health/free-medicine` route (#3885). It lists up to five patient assistance programs, each once at its latest
tax year, with the amount as filed, the tax year and a link to the return; the ⓘ carries how amounts are valued, the state
note and the source. The reviewer found no blocking issue; its one should-fix (one program filling several slots with
different years) was fixed in d5315cc with a test. Approve.

## Scope of Change
- Files changed: 7 (+~300 / -2), web_app and web_docs
- Commits: 0bbfe81 feat(web_app): free medicine panel on the Access to health care story; d5315cc fix(web_app): list each free medicine program once, at its latest tax year
- Range reviewed: `origin/main...feat/2945-free-medicine-panel`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | read on the PR head before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. Every figure comes from the route; `company_name` stays hidden while null; a missing amount reads "No amount filed"; fixtures live only in the test file.
- Personal data: clean. Programs are foundations (public filers); no person is shown.
- Destructive data changes: none.

## Strengths
- Scope label follows the filter the route actually applies (state, else National), not the town scope.
- Every state (loading, error, unavailable, none) says what happened in words.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None open. Fixed: `latestPerProgram` dedupes to one row per program before slicing (verified by test).
### 🔵 Nits / suggestions (Minor)
- `FreeMedicinePanel.tsx`: the "Return" link isn't tracked with `track()` like sibling actions. Optional.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `feat/2945-…`, `Refs #2945` (a slice) |
| Conventional Commits | Yes | co-author trailer present |
| No fabricated data | Yes | see scan |
| Scope label matches filter | Yes | `freeMedicineScopeLabel` |
| Calendar years | Yes | `tax_year` string on the wire |
| Docs | Yes | `company-funding.md` Panel paragraph |
| Tests | Yes | 9 unit tests |

## Test Coverage
`npx vitest run src/components/stance/FreeMedicinePanel.test.tsx` (9 passed), `src/pages/TopicStory.test.tsx` (3 passed),
`npx tsc --noEmit`, `eslint --max-warnings 0` on touched files. Not covered: the panel against a live warehouse (not reachable from this session).

## Verdict
approve
