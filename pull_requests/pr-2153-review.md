---
pr: 2153
branch: fix/1214-milestone-outcome-labels
title: "fix(stories): topic milestone tracks label advanced and blocked outcomes as such"
author: claude (agent session)
reviewed_at: 2026-12-06
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: fix(stories): topic milestone tracks label advanced and blocked outcomes as such

## Summary
Non-data-center topic tracks showed `outcome_group = advanced` as "Approved" and `blocked` as "Denied". That claimed a final project decision where the record says only that the body moved the item forward or stopped it. The PR gives both their own milestone kinds and lanes ("Advanced", "Blocked"), and leaves the data center mapping as it was. API, frontend types, labels, docs and tests move together. The change is small and correct, and the tests pass. One wording nit is left as a follow-up.

## Scope of Change
- Files changed: 6 (+26 / -13)
- Areas touched: api / web_app / web_docs / tests
- Commits: 85b404d fix(stories): topic milestone tracks label advanced and blocked outcomes as such (#1214)
- Range reviewed: `61324da..85b404d`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean (labels only, no figures).
- Personal data / privacy: clean.
- Destructive or bulky data changes: clean.

## Strengths
- Labels now say what the AI reading records, no more (No Fabricated Data, in spirit: no overclaiming).
- The `Record<MilestoneKind, string>` type makes a missing label a compile error. The lanes are positional, so no per-kind colour map needed an update (checked `TimelineChart.tsx` and `chart/toneColors.ts`).
- The docs mapping table is updated in the same PR.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `web_app/src/components/stance/TimelineChart.tsx:438`: the caption "officials approved, denied, tabled or paused the item" still uses data-center verbs on other topics' tracks. Verified by reading the file. Follow-up rather than scope creep.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1214-…`, `Closes #1214` |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Yes | |
| New Python in `packages/` | n/a | |
| dbt for transformations | n/a | |
| Naming | n/a | |
| Keys | n/a | |
| Calendar years | n/a | |
| Scope label matches filter | n/a | |
| Match evidence on filtered tiles | n/a | |
| Docs | Yes | `story-charts-timeline-dumbbell.md` |
| Telemetry and logging | n/a | No new route |
| Tests | Yes | Parametrized API test and vitest lane/label assertions would fail before the change |
| Shared libraries | n/a | No `packages/` change |

## Test Coverage
- Full `pytest`: 4603 passed, 94 skipped.
- `npx tsc --noEmit`: clean. `vitest storyTimeline.test.ts`: 19 passed.
- `ruff check` on changed Python: one I001 import-order warning, already present on `main`.
- Not run against a warehouse (none reachable in this session).

## Verdict
approve-with-nits. Merge once the required CI is green; the caption nit can follow.
