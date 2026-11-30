---
pr: 1597
branch: fix/1596-all-topics-labels
title: "fix(web_app): wrap long topic names and label count ticks on Browse all topics"
author: jcbowyer
reviewed_at: 2026-11-30
reviewer: frontend-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: fix(web_app): wrap long topic names and label count ticks on Browse all topics

## Summary
Lands three still-relevant uncommitted edits from the #1343 worktree, adapted to current main. On desktop, with values
over the dots, a long label in `DumbbellRows` wraps to two lines inside the label column. `countLabel` prints a
fractional axis tick at its value instead of rounding it. The Browse all topics note now says the change is relative.
A fourth edit, a `topic_yoy.py` docstring line, was obsolete and is dropped. The geometry is sound, the other
consumer (`DumbbellChart`) is unaffected and the tests are valid. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 6 (code, tests, one guide)
- Areas touched: web_app, web_docs
- Commits: fix(web_app): wrap long topic names and label count ticks on Browse all topics
- Range reviewed: `origin/main...fix/1596-all-topics-labels`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | read at merge time |
| Documentation Build | read at merge time |
| Backend Tests | read at merge time |
| API Types | read at merge time |
| PR conventions | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean. The rows in the test files are test-only. The `12.5` in the docs is an example of tick formatting, not a data figure.
- **Personal data:** clean.
- **Destructive data changes:** clean.

## Strengths
- The wide wrap is limited to `valuesOverDots`, so the story dumbbell (`DumbbellChart.tsx`) keeps its one-line layout. A test covers this.
- Moving `countLabel` into `utils/topicsYoy.ts` makes it testable and keeps the page file exporting only its component.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `web_app/src/components/stance/DumbbellRows.tsx` `wideTwo` is chart-wide. When any row wraps, every row's label and its change text move from y=32 to y=24, about 4px above the track at y=28. Nothing is clipped. A per-row y would keep one-line rows level. Verified by reading the geometry: the baselines are 24 and 39, rowH is 46, or 58 when a value label sits below the dot.
- The tests don't cover a chart that mixes wrapped and one-line rows when a value label sits below its dot.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | #1596, four parts, `Closes #1596` |
| Conventional Commits | yes | co-author trailer present |
| No fabricated data | yes | |
| New Python in `packages/` | n/a | |
| dbt for transformations | n/a | |
| Scope label matches filter | yes | unchanged |
| Docs | yes | `guides/data-stories.md` updated |
| Tests | yes | `DumbbellRowsWide.test.tsx`, `countLabel` test |

## Test Coverage
Run locally: `npx vitest run src/components/stance src/utils/topicsYoy.test.ts` (17 files, 97 tests passed) and
`npx tsc --noEmit` (clean).

## Verdict
approve-with-nits. Nothing has to change before merge.
