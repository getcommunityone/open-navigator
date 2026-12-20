---
pr: 4942
branch: fix/4880-dumbbell-accessible-names
title: "fix(a11y): match browse-topics dumbbell accessible names to visible row text"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator (read-only review of the range; no specialist subagent)
verdict: approve
---

# PR Review: fix(a11y): match browse-topics dumbbell accessible names to visible row text

## Summary
`/browse-topics/all` failed axe `label-content-name-mismatch` on every `g.sc-row[role=link]`. SVG text nodes concatenated without spaces (`Data centers2.3%7.7%+229%`), and the accessible name inserted `(live story)` between the topic and its values, which axe strips as a parenthetical. This PR spaces the visible SVG text and starts each row's accessible name with the visible label, both values and the right-hand figure. Live axe on the worktree page reported 0 of those violations at desktop and mobile, including `?sort=heat`. Verdict: approve. This file replaces the CI bot auto-review.

## Scope of Change
- Files changed: 6 (+82 / -6), plus this review file
- Areas touched: web_app
- Commits:
  - 4fd16b3b1 fix(a11y): match browse-topics dumbbell accessible names to visible row text
  - 02cd39a18 docs(pr-4942): auto-write rubric review [skip review] (CI bot; this file replaces it)
- Range reviewed: `5cd8f508c..4fd16b3b1`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | skipped (no docs change) |
| Backend Tests | skipped (no Python change) |
| API Types | pending at review time |
| PR conventions | pass |
| Trusted author | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. Tests use labelled fixture rows; the page still reads live topic shares.
- Personal data: clean.
- Destructive data changes: clean.

## Strengths
- Root cause matches axe's tokenizer and parenthetical stripping, confirmed on the live page.
- Accessible name still carries the extra meeting counts and open action after the visible prefix.
- Heat sort includes the visible flame figure in the name.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- Trailing spaces in SVG `<text>` nodes are invisible but required a trim in `DumbbellRowsWide.test.tsx`. Acceptable.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Branch `fix/4880-dumbbell-accessible-names`; PR closes #4880 |
| Conventional Commits | yes | `fix(a11y): ...` |
| No fabricated data | yes | |
| Scope label matches filter | n/a | No filter change |
| Match evidence on filtered tiles | n/a | |
| Docs | yes | No governed behaviour page required for this a11y name fix |
| Tests | yes | Helper tests plus axe on the live worktree page |
| Frontend UX | yes | Visible labels unchanged |

## Test Coverage
- Reproduced 8 desktop and 8 mobile `label-content-name-mismatch` nodes on `localhost:5173`.
- Worktree `127.0.0.1:5174`: 0 violations at `1440×900` and `390×844`; 0 with `?sort=heat`.
- `npx vitest run` on touched tests: 26 passed.
- `npx tsc --noEmit`: clean.
- `npx vite build --outDir /tmp/on-4880-vite-build`: OK.
- `npx eslint` on changed files: clean.

## Verdict
approve. Merge once required CI is green on the latest commit and there is no conflict with `main`.
