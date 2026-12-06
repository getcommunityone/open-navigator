---
pr: 2157
branch: fix/1236-drop-ai-reading-text
title: "fix(stories): drop remaining "AI reading" sentence text from the box map"
author: claude (agent session)
reviewed_at: 2026-12-06
reviewer: coordinator
verdict: approve
---

# PR Review: fix(stories): drop remaining "AI reading" sentence text from the box map

## Summary
Most of #1236 had already landed (#1277, #1283). This removes the last visible "the AI read" caption on the home box map, cleans stale JSDoc examples, updates the guide that quoted the old wording, and adds a regression test. Small and correct.

## Scope of Change
- Files changed: 4 (+16 / -7)
- Areas touched: web_app / web_docs
- Commits: 72332fd fix(stories): drop remaining "AI reading" sentence text from the box map (#1236)
- Range reviewed: `61324da..72332fd`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data in a served path: clean (wording only; no figures added, and nulls still yield no sentence). Personal data: clean. Destructive data changes: none.

## Strengths
- It checks the rest of the surface the issue lists (stanceLine, positionLine, leanLine, aria summary, StoryCountyMap) and leaves it alone because it is already clean, rather than churning it.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The issue names a county-map vitest case; the county map was already clean, so none was added. Acceptable.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1236-drop-ai-reading-text`, `Closes #1236` |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Yes | |
| Scope label matches filter | Yes | |
| Docs | Yes | Updated in the same PR |
| Tests | Yes | See below |
| Others | n/a | No api/, dbt, packages/ change |

## Test Coverage
`tsc --noEmit` clean; `vitest run` 1697 passed. The new `stateCountsLine.test.ts` case would fail on any reintroduced "AI read" in the hover lines.

## Verdict
approve. Merge once the required CI is green.
