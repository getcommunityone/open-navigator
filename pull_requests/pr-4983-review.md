---
pr: 4983
branch: fix/4881-visible-neutral-line
title: "fix(neutrality): show NEUTRAL_LINE on pages the audit found missing it"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator
verdict: approve
---

# PR Review: fix(neutrality): show NEUTRAL_LINE on pages the audit found missing it

## Summary
The nine routes named in #4881 now show the exact `NEUTRAL_LINE` in the page text. Home puts the line in How we know, and the numbers card rows are still present. Local tests, typecheck, production build and a browser pass on the worktree Vite server all succeeded. Verdict: approve.

## Scope of Change
- Files changed: 14 (+59 / -0)
- Areas touched: web_app
- Commits: 322ba6358 fix(neutrality): show NEUTRAL_LINE on pages the audit found missing it
- Range reviewed: `d06bcbded..322ba6358`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean
- Fabricated data: clean; the change only renders the existing constant
- Personal data: clean
- Destructive data changes: clean
- Nonprofit and neutral: the PR adds the required line; no position is taken

## Strengths
- Uses the existing `NEUTRAL_LINE` export, word for word.
- Home placement leaves the numbers card and its KPI rows in place.
- Render tests cover DecisionDetail, PeopleFinder and DecisionStancePage.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- The source-file test only checks that each page mentions `NEUTRAL_LINE` or `NeutralLineNote`. The render tests and the browser pass cover the visible text on the pages they load.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Closes #4881; branch `fix/4881-visible-neutral-line` |
| Conventional Commits | yes | `fix(neutrality): ...` |
| No fabricated data | yes | |
| Neutrality line | yes | exact AGENTS.md wording |
| Home numbers card | yes | card and KPI rows unchanged |
| Tests | yes | vitest, tsc, build |

## Test Coverage
- `npx vitest run` on the touched tests: 45 passed
- `npx tsc --noEmit` and `npm run build` succeeded
- Browser: all nine routes on `http://localhost:5174` showed the line

## Verdict
approve
