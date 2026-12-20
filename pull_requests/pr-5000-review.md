---
pr: 5000
branch: fix/4879-matrix-axe
title: "fix(a11y): clear serious axe findings on the matrix analysis page"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator
verdict: approve
---

# PR Review: fix(a11y): clear serious axe findings on the matrix analysis page

## Summary
The five serious axe findings on `/data-explorer/matrix` are addressed: off-screen text is no longer faded to 0.25 opacity, KPI labels have a permitted role, chart SVGs are not nested interactive groups, figures are keyboard-focusable, and the band button name matches its visible words. Axe on the worktree server reported 0 serious/critical findings at desktop and mobile. Verdict: approve.

## Scope of Change
- Files changed: 9 (+46 / -8)
- Areas touched: web_app
- Commits: 42e618605 fix(a11y): clear serious axe findings on the matrix analysis page
- Range reviewed: `8a6da7999..42e618605`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean
- Fabricated data: clean
- Personal data: clean
- Destructive data changes: clean

## Strengths
- The 1,389 contrast failures came from one fade rule, and the fix keeps the slide-in motion.
- Rechecked axe after the change at both viewports named in the issue.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- Off-screen sections no longer dim. The slide still marks which section is live.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Closes #4879 |
| Conventional Commits | yes | |
| Tests | yes | source tests plus axe |
| Frontend build | yes | local tsc and build |

## Test Coverage
- axe: 0 serious/critical at 1440×900 and 390×844
- vitest a11y4879: 4 passed
- tsc and npm run build succeeded

## Verdict
approve
