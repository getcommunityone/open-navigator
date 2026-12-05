---
pr: 1765
branch: fix/1724-over-time-map-phone
title: "fix(stories): on a phone the Over time map is as tall as the room allows, and a site is at least 6px wide"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: fix(stories): on a phone the Over time map is as tall as the room allows, and a site is at least 6px wide

## Summary

The PR closes #1724. On a phone the Over time map is now as tall as the room allows (207 to 226px at 390 x 844, where
it was 123px), and a site's mark is at least 6px wide (it was 1 to 3px). The reviewer read the phone layout's code, the
map and the check, and found nothing blocking. It found three things worth fixing. The map's key showed a ring where the
map draws squares, which mattered once the note that explains the square waits behind "More". The loosened loop guard
would have let a slow loop run for ever. And with the browser's bars showing, the map can be cut too small to read. The
first two are fixed on the branch. The third is a choice, kept and now said plainly in the docs, with #1764 filed for
the room that causes it.

## Scope of Change

- Files changed: 13 (+418 / -25) when reviewed, 17 (+542 / -32) with the review fixes, plus this review file
- Areas touched: web_app, web_docs
- Commits (apart from merges and the bot's review file): 7139e986 (the change), 9f02d921 (the design page), eee0fc51 (the
  review's fixes), 14ab82a7 (a docs note)
- Range reviewed by the subagent: `origin/main`..9f02d921. The later commits were checked by the coordinator.

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | re-runs on the head commit |
| Documentation Build (Docusaurus) | re-runs on the head commit |
| Backend Tests (Python) | re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | re-runs on the head commit |
| PR conventions (linked issue) | re-runs on the head commit |

Local, on the head commit: `npx vitest run` 156 files and 1,369 tests pass; `npx tsc --noEmit` clean; `npx eslint` on
the changed files clean.

`e2e/over-time-phone.check.mjs`, by hand, against dev servers reading the live API, on the head commit's code:

| | main (`35242342`), Chromium | this branch, Chromium | Firefox | WebKit |
|---|---|---|---|---|
| Result | 49 checked, 19 failed | 49 checked, 0 failed | 49 checked, 0 failed | 49 checked, 0 failed |
| Oregon's map at 390 x 844 | 318 x 123px, zoomed to 0.86 | 318 x 226px, no zoom | 318 x 207px | 318 x 226px |
| Narrowest mark at 390 x 844, Oregon | 2.7px | 6.0px | 7.1px | 6.0px |
| Oregon's map at 390 x 664 | 279 x 62px, controls 16px under the bar | 279 x 77px, controls above the bar | 306 x 60px | 318 x 60px |
| The country's map at 390 x 664 | 279 x 62px, controls 40px under the bar, marks 0.8px | 279 x 56px, controls above the bar, marks 6.0px | 306 x 56px | 318 x 36px |

No regression, on the head commit's code in Chromium: `site-taps` 35 checked, 0 failed; `story-load-steady` 20, 0;
`matrix-squares` 19, 0. Before the review's fixes: `site-taps` 35, 0 in Firefox and WebKit as well, `story-deep-link`
36, 0, and `story-fit` 18 screens that don't fit against 20 on main (the Over time screens now fit at both of its sizes;
one other screen failed once in that run and fitted in five loads on its own, with main's numbers).

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. Mark sizes and heights are layout only; no figure or wording is added. The
  numbers in the docs are measurements, with their date.
- Personal data, privacy and data ethics: clean.
- Destructive or bulky data changes: clean.

## Strengths

- The units hold through the fit. The first cut is measured with no zoom, so its `max-height` is in the block's own
  pixels and the zoom then scales it; the last cut converts screen pixels back with the zoom actually applied, including
  when the burst rule holds it.
- Nothing is left on the map by accident: every measure starts by clearing the cap, as does the hook's cleanup.
- Shortening the map cannot feed the observers: the reset and the cut happen inside one measure, so the size they see is
  the same, and the content observer watches added and removed nodes only.
- The mark's size on a wide screen is unchanged (no floor is asked for there), and the tap code has its own 12px radius
  on screen, so larger marks do not change what a tap finds.
- The observer on the map only stores a size, rounded to the half pixel, and a mark's size does not change the map's box.
- The check's 200px item applies where the issue asks (390 x 844, a state), and its note item fails when the note is
  missing from the page, so it cannot pass on nothing.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **The key showed a ring where the map draws a square, and the docs said the key named the square. Fixed on the
   branch.** On a phone the note that explains the square now waits behind "More on this screen", so on landing a reader
   saw outlined squares on the map and a round ring in the key. The key has an outlined-square shape (`box` in
   `ChartFrame`) and uses it for "Start date not on record", on every screen size, with a test. The docs and a comment
   now say what is on screen on landing: the headline counts the sites "listed by 2026 with no earlier date on record",
   and the key shows their mark. The note's other point, that such a site may be older than its year, is one tap away.
2. **The loosened loop guard would not have stopped a slow loop. Fixed on the branch.** Twelve measures in two seconds
   stops a layout that measures on every frame, but one paced by a timer every 200ms measures ten times in two seconds
   and would have run for ever; the old limit of six would have caught it. The guard is now a function of its own with
   tests (`fitLoopGuard.ts`) and has a second limit: forty measures with no quiet two seconds between any two. The
   comment's "about seven times in a second" is replaced by the measurement it came from (seven in 1.1 seconds on the
   Over time screen, December 4, 2026).
3. **With the browser's bars showing, the map can be cut too small to read. Kept, and said in the docs.** At
   390 x 664 the screen has about 170px for the whole figure. The fit keeps the controls and "More on this screen"
   above the bar and gives the map what is left: 60 to 77px for a state, 36 to 56px for the country, where about 2,300
   marks of 6px run together. For the country in WebKit that is shorter than on main (36px against 62px, where main's
   controls were 40px under the bar). The other choice is a taller map whose controls can only be reached by scrolling
   inside the screen, which is what main did and what the usability reviews faulted. Here everything can be reached and
   "More on this screen" shows the map at its full size. The room above the panel is the cause, and #1764 takes 53px of
   it back; this screen is to be measured again there.

### 🔵 Nits / suggestions (Minor)

1. **The repeated caption was hidden under 640px, and the fit runs under 768px.** The rule is at 767px now. Fixed.
2. **The note moves out of the headline's block one render after mount**, because the media query hook answers false on
   its first render. It shows for about a frame and the fit measures again. It corrects itself; a hook that answers on
   the first render would remove it, for every page that uses it. Left.
3. **The note is before the panel in the document and after it on screen**, as the screen's other extras are. It is not
   reachable by anyone until "More on this screen" is opened. Left: the same pattern as the statement and the notes.
4. **A mark can be the wrong size for one frame** after the map's size changes, until the stored size catches up. Left.

Found by the coordinator in the browser before the review:

- The first build let a block through under the map and pushed "More on this screen" under the bar. Two causes: the
  moved note had no place in the phone's order and sorted above the card while the fit read the panel's position; and
  the loop guard had switched the fit off before the map had its height.
- The size floor did nothing at first: the observer started before the map's `<svg>` existed and never started again.
  It now starts when the `<svg>` mounts.
- A square was 0.65 of a dot's width, so it stayed under the floor; it has the same floor now.
- Firefox drew the map 188px tall at 390 x 844, 12px short. Hiding the line that repeats the map's title gave the map
  that room in all three engines.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1724-over-time-map-phone`; `Closes #1724`; two dated comments on the issue (the measurements, then the names added); follow-up #1764 |
| Conventional Commits | Yes | `fix(stories): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean; the key's shape now matches the map's mark |
| Scope label matches filter | Yes | Unchanged: the map's title and the screen's headline name the place as before |
| Docs | Yes | `guides/data-stories.md` ("What a phone keeps and what waits"), `development/story-vote-direction-and-phone-fit.md`, the design page; corrected in review |
| Tests | Yes | Unit tests written first for the mark's sizes, the flexible part's cut, the loop guard and the key's shape; a browser check that fails on main and passes here in three engines, run by hand |
| Python, dbt, naming, keys, years, match evidence, telemetry | n/a | Front end and docs only |

**Issue #1724 "Done when":** at 390 x 844 the map is at least 200px tall for a state with the year controls in view on
landing (met: 207 to 226px in three engines); a site's dot is at least 6px wide on a phone and an outlined square is
still read as a square (met: both have the floor, and the key shows the square); `site-taps` and `story-deep-link`
still pass (met); `data-stories.md` says what the phone layout keeps and what it moves behind "More on this screen"
(met).

## Test Coverage

Unit: the dot's radius and the square's side (wide screen, the floor, the limiting side, no size yet); the flexible
part's cut and its edges; the loop guard (a loop on every frame, a slow loop, an ordinary load, measures with quiet
gaps, starting over); the key's outlined square. Browser, by hand: three phone sizes, a state and the country, three
engines. Not covered: the wiring of the flexible part and the observer in a unit test (no DOM test library; the browser
check covers them); other screens with a figure-first layout (this is the only one); a real phone.

## Verdict

approve-with-nits. Two of the three Important findings are fixed on the branch; the third is a stated choice with
#1764 for its cause. Merge when the required checks are green on the head commit.
