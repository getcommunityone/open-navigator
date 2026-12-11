---
pr: 3204
branch: feat/3197-map-quote-controls
title: "feat(home): quote controls on the map beside the place (#3197)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (Claude Opus 5.5); frontend-only change, no subagent
verdict: approve-with-nits
---

# PR Review: feat(home): quote controls on the map beside the place (#3197)

## Summary
The owner asked for simple controls to step through a place's meetings, and the sound button, on the map, "so the user
does not have to move their mouse so much". This PR moves the quote card's Previous / Next / sound buttons out of the left
column and into a small pill drawn just under the state (national) or county (drilled) whose meeting the card plays. On
the national map, where there were no step buttons before, Previous and Next now step through the state's quotes. The
card, video and quote stay in the left column, so the home numbers card rule holds. `AGENTS.md` gets a dated owner
exception to "Nothing is laid over the map" for this pill alone. Because the PR changes the agent rules, it waits for
the owner to say "merge". Verdict: approve-with-nits.

## Scope of Change
- Files changed: 7 (+~400 / -~60), plus this review
- Areas touched: web_app (home maps, stance CSS), web_docs, AGENTS.md
- Commits: 96f2b58ba feat(home): quote controls on the map beside the place (#3197); 183dd1c2e refactor(home): drop the
  left card's unused button styles and a stray comment (#3197); two merges (origin/main, the review bot)
- Range reviewed: `origin/main..183dd1c2e`

## Scans
| Scan | Result |
|---|---|
| Secrets | none |
| Fabricated data in a served path | none: the pill shows only "n of N" from the real quote list's length |
| Personal data | none: nothing stored but the sound choice (`sessionStorage`, already so since #2975) |
| Privacy and data ethics | none |
| Destructive or bulky data changes | none |

## Repo rules
| Rule | Result |
|---|---|
| Issue first | #3197 with Problem, Done when, Contract, Read first; branch `feat/3197-map-quote-controls`; `Closes #3197` |
| Conventional Commits | yes, with the co-author trailer |
| Docs with the change | `site-look-and-navigation.md`, new decision section (11 Dec 2026, #3197); the #2975 section points to it |
| Home numbers card stays (#2630) | holds: the KPI rows and the card are untouched; the card still sits below the numbers card |
| Agent rules changed | yes (`AGENTS.md`): **waits for the owner to say "merge"** |
| UX simple first | one small pill, only when there is something to step or a recording to unmute; no new colour or layer |

## Findings

### 🔴 Blocking
None.

### 🟡 Should fix
None. One found during the browser check was fixed before the PR. If the pointer crossed the pill on its way to another
state, the pill's hold kept it on the old state after the hold ended, because the rested-place effect only re-ran when the
pointed place changed. `useRestedPlace` now bumps a counter on release, so the place under the pointer is picked up.
Re-checked in the browser: TX → WY → WA → CA each moved the pill.

### 🔵 Nits
- `StoryStatesMap.tsx`: `lastShown.current.set(...)` writes a ref during render. That's harmless here (idempotent, read
  only by the pill's `onHold`), but a `useEffect` would be the textbook place. Left as is: moving it would lag the pill
  one render behind the card.
- `MapQuoteControls` places itself on window resize and when its inputs change. A layout change that moves the map
  without a window resize (a column opening) would leave it one hover stale until the next place. The map's column
  doesn't change width on the home page today.
- `react-refresh/only-export-components` warns on `MapQuoteControls.tsx`, because it exports the hooks and helpers next
  to the component. Other home files share this pattern (`MapMeetingKpis.tsx`).

## Verification
- `npx tsc --noEmit`: clean.
- vitest: the new `MapQuoteControls.test.tsx` has 10 tests (placement below, flip above, frame clamp, CTM mapping, no
  matrix, step text, disabled ends, sound state, nothing for a single silent quote). 209/209 pass across the 17
  home/stance test files that touch these maps.
- eslint: no new errors. `StoryStatesMap.tsx` + `HomeShapeMap.tsx` show 17 problems (6 errors, all irregular-whitespace
  on lines this PR doesn't touch), the same as on main.
- Browser check on a worktree vite against the local API, 1440×900:
  - **National, short-term rentals**:
    - The pill sits under Wyoming, Washington and California, and above Texas's drill badge (no room under Texas).
    - ‹ steps California 3→2→1 of 3, and the left card changes meeting each time (Santa Rosa → Santa Rosa → Bakersfield).
    - Sound toggles `aria-pressed` and unmutes the player in place.
  - **Drilled, data centers, Alabama**: the pill sits under Coffee County, › goes 1→2 of 2, the card follows, and the
    left card has no buttons.
  - No county quote card on Virginia (data centers) or California (short-term rentals), the same on main. Those
    drilled maps serve county quotes only from meetings we've read, and none are read there yet.

## CI Status
To be read on the head commit before merge: Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions.
