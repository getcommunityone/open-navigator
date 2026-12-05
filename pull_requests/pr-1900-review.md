---
pr: 1900
issue: 863
branch: fix/863-matrix-share-denominator
title: "fix(web_app): the Matrix map's Pivot Share column uses the Share section's U.S. total"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: coordinator (Claude Opus 5.5, nightly self-patch run); the author of the change, so not an independent read
verdict: approve-with-nits
---

# PR Review: fix(web_app): the Matrix map's Pivot Share column uses the Share section's U.S. total

## Summary

The Share section divided by the 50 states and DC; the Pivot's Share column divided by every row, Puerto Rico
included, so one state could show two shares on the page. The PR puts the whole in one set of helpers in
`components/matrix/data.ts`, used by both sections; the Pivot now shows "—" for Puerto Rico and its caption names the
whole. Helper tests fix the denominator. Nothing blocks. The sections themselves were not rendered, and the Total
row's share changes meaning slightly (said below).

## Scope of Change

- Files changed: 5 (+87 / -17), plus this review file
- Areas touched: web_app, web_docs
- Commits: 5abef5f fix(web_app): the Matrix map's Pivot Share column uses the Share section's U.S. total
- Range reviewed: merge base with `main` (b05c7b8)..5abef5f

## CI Status

Queued when this was written. Local: `npx vitest run` 172 files, 1489 tests passed; `npx tsc --noEmit` clean;
`npx eslint` 0 errors and the same 2 `react-refresh` warnings `main` has in `PivotSection.tsx`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. Shares are computed from the loaded ACS rows; with nothing in the whole the
  helper returns null and the column is not shown, never a share of zero. Test rows are stand-ins.
- Personal data: clean (state aggregates). Destructive changes: none.

## Strengths

- One helper, as the issue's contract asks, with the label exported beside it so both captions say the same whole.
- `usWholeTotal` returns null rather than 0, so no division by zero and no invented share.
- The Pivot caption names who is outside the whole by name (`nameList`), from the rows, not a hard-coded "Puerto Rico".

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **The Total row's share now counts only rows inside the whole.** In a region group that holds Puerto Rico, the
   Total row's share drops by Puerto Rico's part (its count still appears in the Total row's count column). That is
   consistent with the new rule, and the guide says so, but it is a change a reader of that table may notice.
2. **The wiring is read, not rendered.** The tests cover the helpers; that `PivotSection` and `ShareSection` call them
   was checked by reading the code (both need the full Matrix context to render).

### 🔵 Nits / suggestions (Minor)

1. `ShareSection`'s legend chips still re-share the shown total when a segment is hidden; that is a separate,
   documented interaction and unchanged.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/863-matrix-share-denominator`; `Closes #863`; the issue has the four parts |
| Conventional Commits | Yes | `fix(web_app): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| Scope label matches filter | Yes | Each section's caption names the whole its shares are of |
| Docs | Yes | `guides/data-explorer-matrix-map.md` |
| Tests | Yes | 4 new tests failed before the fix |

## Test Coverage

Covered: the whole, one share per state, Puerto Rico and missing values, no whole. Not covered: rendering the two
sections.

## Verdict

approve-with-nits. Nothing must change first. The owner merges.
