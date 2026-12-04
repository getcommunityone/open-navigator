---
pr: 1703
branch: fix/1698-over-time-map-play-touch
title: "fix(stories): the Over time timeline shows its map on a phone, waits for Play and has touch-size controls"
author: jcbowyer
reviewed_at: 2026-12-03
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: fix(stories): the Over time timeline shows its map on a phone, waits for Play and has touch-size controls

## Summary

The PR fixes the phone review's blocking finding (#1689): on a phone the Over time map was behind "More on this
screen" while the timeline played by itself. Now the timeline waits for Play, nothing animates on landing, and the map
with its year controls is one figure that comes first on a phone. Touch controls are 44px and keep that size when the
layout shrinks the map. The review found one Important fault, a remount when the window crosses the phone width, and
it is fixed on the branch. What remains is thin test coverage of the interactive parts, which the PR states.

## Scope of Change

- Files changed: 10 (+240 / -55 before the review fixes), plus this review file
- Areas touched: web_app, web_docs
- Commits:
  - 376aabe9 fix(stories): the Over time timeline shows its map on a phone, waits for Play and has touch-size controls
  - a follow-up commit with the review fixes below
- Range reviewed: merge base with `main`..376aabe9

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | re-runs on the head commit |
| Documentation Build (Docusaurus) | re-runs on the head commit |
| Backend Tests (Python) | re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | re-runs on the head commit |
| PR conventions (linked issue) | pass |

Local, on the head commit: `npx vitest run` 137 files and 1,161 tests pass; `npx tsc --noEmit` clean; `npx eslint` on
the changed files clean. The `e2e/` checks were not run (they need the local API).

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. The test fixture is plainly test data (`sites: []`) and stays in the test.
- Personal data, privacy and data ethics: clean. No person, quote or name is touched.
- Destructive or bulky data changes: clean.

## Strengths

- Playback can't start by itself: the autoplay effect is gone, and both `playing` and `moved` are cleared when the
  screen is left. The rules are pure functions with tests (`restYear`, `playStart`, `dotEnters`).
- `useScreenFit.reset` removes `--fit-zoom` with `zoom`, so no stale value survives, and the CSS reads it only under
  `.dc-tl-stage[data-fit-zoom]` inside `pointer: coarse`. Desktop rules are unchanged (the diff only adds rules).
- No test or `e2e/` check still selects the old button names, and the docs describe what the code does.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **`web_app/src/components/stance/StoryScreenFrame.tsx`, the `figureFirst` order. Fixed on the branch.** The two
   orders were two fragments whose children sat at the same index, so React unmounted and remounted the timeline and
   the summary strip whenever the media query flipped. `useMediaQuery` starts false and flips in an effect, so every
   phone load mounted the panel twice, and turning the phone reset the year and playback. Verified by reading
   `useMediaQuery.ts` and the JSX. Fix made: both blocks are keyed fragments in an array, so a flip reorders them.

### 🔵 Nits / suggestions (Minor)

1. **`SitesTimelinePanel.tsx`, the reset on new data. Fixed on the branch.** A refetch during playback set the year
   to rest and kept playing. It now also stops and clears `moved`.
2. **`SitesTimelinePanel.tsx`, leaving the screen. Fixed on the branch.** The year stayed where the reader left it, so
   coming back didn't open at rest. Leaving now puts the year back.
3. **`SitesTimelinePanel.tsx`, the new `<figure>`. Fixed on the branch.** It had no accessible name. It now has one.
   `ChartFrame` renders a labelled group, not a figure, so there is no figure inside a figure.
4. **`playStart`.** Paused on a projected year (after the resting year), Play starts from the first year. The docs
   describe carrying on only from an earlier year, so this matches them.
5. **Tests.** The rendered test uses static markup, so it covers the first paint and the labels. Nothing tests a
   press of Play or Pause, the `moved` flip, the stop on leaving, the phone order, `--fit-zoom` being set and removed,
   or the touch CSS. These were checked by hand in a browser (see the PR's Verification).

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1698-over-time-map-play-touch`; `Closes #1698`; the issue has the four parts and a dated note moving the deep-link line to #1702 |
| Conventional Commits | Yes | `fix(stories): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| Docs | Yes | `guides/data-stories.md` (Motion, phone layout) and the design page's rule 5 |
| Tests | Partly | The rules have tests written first; the interactive behaviour is covered by a browser check, not a test (nit 5) |
| Python, dbt, naming, keys, years, scope label, match evidence, telemetry | n/a | Frontend and docs only |

**Issue #1698 "Done when":**

- Met: opens paused on its latest real year and plays on a press; the map and key are in view on a phone on landing
  on the screen; the year controls don't say Next or Back; the docs and the design page are updated.
- Met by a hand check only: 44 x 44px controls on touch (measured with the touch rules applied by hand, because the
  test browser has no touch pointer).
- Not met, and stated in the PR: "`web_app/e2e/` checks the phone layout shows the map". No e2e check was added.
- Moved to #1702 by a dated note: the deep link landing on the right screen.

## Test Coverage

Unit tests: the resting year, where Play starts, when a dot may make an entrance, and the panel's first paint (Play
shown, resting year). Browser checks at 390 x 844 and 1440 x 900 are listed in the PR. Not covered by any automated
check: the phone layout, the touch sizes, and playback itself.

## Verdict

approve-with-nits. The Important finding is fixed on the branch. Merge when the required checks are green on the head
commit. The phone e2e check for this screen is owed and tracked in #1710.
