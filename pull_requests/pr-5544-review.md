---
pr: 5544
issue: 5528
branch: fix/5528-pins-inside-their-place
title: "fix(dbt): map points outside a decision's own town are no longer drawn"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude-code (self-review)
head_sha: d22aaef4da45a4179e9469aa752f8b813230de6d
verdict: approve-with-nits
---

# PR Review: map points outside a decision's own town are no longer drawn

## Summary

`decision_place_label` keeps every row and label, and gives null coordinates when the point is farther from the
government's centre than twice the radius of a circle of its area. That is the measure the issue used to count the 27.

## Checked

- Both new db tests failed before the fix (the outside points were served) and pass now.
- The model, its dbt unit test and the new dbt test pass with `dbt build` in a cut-down project on a throwaway Postgres.
- Whole suite: 12,038 passed, 114 skipped. The data contract is current.
- Scans: no secrets, no served made-up data (test places are invented), no personal data, no deletions.
- Names, grain, columns and types are unchanged. `jurisdictions` is joined on its primary key, so no row is added or lost.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None in the code. Before relying on it, the owner's machine should confirm on the warehouse that the row count is
unchanged and only the outside points became null. This session can't reach the warehouse.

### 🔵 Nit (Minor)

- The measure is a circle, not a boundary. A point just over the line of a neighbouring town can still pass, and a real
  point at the far end of a long, thin county could be dropped. The label stays in both cases.
- A government with no centre or area keeps its points, since nothing shows they are outside. The Topic map's own check
  in #5531 drops them, so the two differ there.
