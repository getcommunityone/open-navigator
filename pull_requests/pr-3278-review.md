---
pr: 3278
branch: fix/3275-map-line-steady-height
title: "fix(home): the line over the map keeps its height, so the map stays under the pointer (#3275)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (Claude Opus 5.5); one-component change, no subagent
verdict: approve
---

# PR Review: fix(home): the line over the map keeps its height (#3275)

## Summary
The owner saw the drilled map "gyrate" under the mouse. The reads line over the map (`ReadsSummary`) changed between one
and two lines with the hovered county, which moved the map 19 px under a still pointer, onto a neighbouring county and
back. The line now reserves two lines and never shrinks once a longer line has needed more. Verdict: approve.

## Scope of Change
- Files: `ReadsSummary.tsx`, new `ReadsSummary.test.tsx`, `site-look-and-navigation.md` (decision section)
- Commit: 89b28d9fa
- Range reviewed: `origin/main..89b28d9fa`

## Scans
Secrets, fabricated data, personal data, privacy, destructive changes: none. No data or API change.

## Repo rules
| Rule | Result |
|---|---|
| Issue first | #3275 has the four parts; branch `fix/3275-...`; `Closes #3275` |
| Conventional Commits | yes, with the co-author trailer |
| Docs with the change | `site-look-and-navigation.md`, Decision (11 Dec 2026, #3275) |
| UX simple first | no new element; only a steady height |

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nits
- The grow-only height is kept per mounted line. After the window is made much wider, the line can keep a little extra
  space until the page is reloaded. That's harmless, and better than any movement under the pointer.
- The `min-height` is written straight to the element in a layout effect, not through React state. That's on purpose:
  a state update would re-render the map for each new height.

## Verification
- Hold-still browser check at the owner's window (1370×715 at 1.25×), drilled Alabama data centers, 61 points:
  - Before: 15 points flipped between two counties, and the map moved 19 px.
  - After: the map never moved. The only change was the first hover, from the state's line to Marshall County, which is expected.
- `npx tsc --noEmit`: clean. vitest `ReadsSummary.test.tsx`: passes.
- CI on 89b28d9fa: Frontend Build, Documentation Build, Backend Tests, API Types and PR conventions all pass.
