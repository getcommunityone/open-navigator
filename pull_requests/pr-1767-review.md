---
pr: 1767
branch: fix/1359-phone-fit-last-stage
title: "fix(stories): on a phone every story screen fits above the bottom bar"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: fix(stories): on a phone every story screen fits above the bottom bar

## Summary

The PR closes #1359 and #1338. On a phone, 13 story screens still ran under the bottom bar, most with "More on this
screen" under the bar too, so a reader could not reach what was hidden. The cause was the last stage of the phone
layout (`useScreenFit`). The reviewer read the hook whole and the charts it measures, and found nothing blocking. It
found four things worth fixing, all about what the new rules may hide: the line that says where a chart's numbers come
from, a card the reader had just opened, a chart's key or drawing in a rare last stage, and a zoom rule relaxed further
than was proven safe. All four are fixed on the branch. With them `e2e/story-fit.check.mjs` reports that every screen
fits.

## Scope of Change

- Files changed: 10 (+313 / -32) when reviewed, 10 (+366 / -37) with the review fixes, plus this review file
- Areas touched: web_app, web_docs
- Commits (apart from merges and the bot's review file): bd6cc44c (the change), 9adfb8d8 (the design page), 35c5ce6b (the
  review's fixes)
- Range reviewed by the subagent: `origin/main`..9adfb8d8. The last commit was checked by the coordinator.

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | re-runs on the head commit |
| Documentation Build (Docusaurus) | re-runs on the head commit |
| Backend Tests (Python) | re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | re-runs on the head commit |
| PR conventions (linked issue) | re-runs on the head commit |

Local, on the head commit's code: `npx vitest run` 158 files and 1,381 tests pass; `npx tsc --noEmit` clean;
`npx eslint` on the changed files shows the one warning `main` already has in `TimelineChart.tsx`.

Browser checks, by hand, against a production build of the head commit's code reading the live API, December 4, 2026:

| Check | main (`bac0f770`) | this branch |
|---|---|---|
| `story-fit` (the country, Alabama, the gun story for Alabama; 360 x 740 and 412 x 915) | 13 screens don't fit | all screens fit |
| `story-fit`, Texas and Florida | not run | all screens fit |
| `matrix-squares` | passes | 19 checked, 0 failed in Chromium and Firefox; WebKit, see below |
| `over-time-phone` | passes | 49 checked, 0 failed in each of three engines |
| `story-load-steady` | passes | 20 checked, 0 failed in each of three engines |
| `site-squares` | passes | 46, 49 and 43 checked, 0 failed in Chromium, Firefox and WebKit |
| `story-header-phone` | passes | 10 checked, 0 failed in each of three engines |
| `site-taps`, `story-deep-link` (Chromium) | pass | 36 and 36 checked, 0 failed |

`matrix-squares` in WebKit failed once in the full run (15 checked, 3 failed: on the iPhone 13 profile the screen stood
unzoomed from 6 to 17 seconds, and the desktop profile timed out before any square was drawn). That run shared the
machine with two other sets of browser checks, at a load average of about 10, and the page painted five frames a
second. Run twice more on its own it passed both times (19 checked, 0 failed). It is recorded here as a result under
load, not as a pass that was always there.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. The change hides and resizes; no figure or wording is added. The numbers in
  the docs are measurements, with their date.
- Personal data, privacy and data ethics: clean.
- Destructive or bulky data changes: clean.

## Strengths

- Every path that hides something sets the flag that shows "More on this screen", so nothing waits with no way to
  reach it. The one path that does not (the flexible part's cut) hides nothing.
- "More on this screen" cannot be hidden with an emptied wrapper: it is a direct child of the column and is left out of
  the test.
- The list of taken-apart wrappers is reset at the start of every measure, so nothing stale is judged.
- The trend chart's hooks stand before its early returns, its callback refs are stable, and the first render on a
  desktop is the same form as before.
- A host that is not shown gives a width of 0, and the chart then keeps the width it had.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking): all four fixed on the branch

1. **The line that says where a chart's numbers come from was the first thing to wait, and it can carry a caveat.**
   `ChartFrame` draws its source line last, after the key, and the fit hid the parts after the drawing last one first.
   The yearly heat chart's source line ends "Years with fewer than 20 rated speakers are left out": with it behind
   "More", the reader saw boxes with years missing and nothing to say why. The same stage ran before any zoom was
   tried, so one pixel too many was enough. **Fixed:** the source line never waits, as the key never did (`KEPT`), and
   a zoom of up to a tenth is tried first: a block that fits at 90% or more is zoomed and nothing is hidden.
2. **A milestone's card the reader had just tapped could be hidden at once.** On a phone a tap on the trend chart's
   list opens the card under it. The fit measured again, found the frame too tall, and sent the card behind "More":
   the tap seemed to do nothing. **Fixed:** the chart marks a card the reader opened (`data-fit-keep`) and the fit
   never hides one. The card shown by default on arrival is not marked and can wait with the list it came from; the
   docs say so.
3. **The last stage could still take a chart's frame apart.** Too tall at the smallest zoom, a block that is not a
   figure keeps "its first real block" and hides the rest. For a chart's frame that first block is its title, so the
   key or the drawing could wait while the title stayed, which is the fault the PR set out to remove. No screen is in
   that state today. **Fixed:** the stage leaves a chart's frame alone, as it does a figure.
4. **The rule that holds a zoom steady was dropped for any block with one registered chart.** A zoom found by the
   search is the same every time only if every chart in the block has told the fit its height. With one that has not
   (the dumbbell rows, the local actions, the county map), the search's answer changes a frame later and only the loop
   guard would stop it. No panel mixes the two today. **Fixed:** the rule is dropped only when every chart in the block
   has registered (`settled`).

### 🔵 Nits / suggestions (Minor)

1. **A wrapper with words of its own could be hidden as empty.** The test looked at child elements only. Fixed: a
   wrapper with its own text stays.
2. **The width on screen is read from the element's box**, which also takes in a transform on a parent (a screen
   sliding in with a scale). No screen scales today. Left.
3. **Most of the new rules have no unit test**: what counts as after the drawing in a real frame, what is in the page's
   flow, the list's rows, the marked extras. They need a layout, and the project has no DOM test library; the browser
   checks cover them and are run by hand. Left, and said in "Test Coverage".
4. **The notes under some charts are separate blocks**, so they waited behind "More" before this PR and still do. The
   docs now say which parts never wait (the key, the source line, what the reader opened) instead of implying that
   only detail does.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1359-phone-fit-last-stage`; `Closes #1359`, `Closes #1338`; dated comments on both hold the counts |
| Conventional Commits | Yes | `fix(stories): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean; finding 1 was about a caveat going out of sight, and is fixed |
| Scope label matches filter | Yes | Unchanged: titles and scope labels are never among the parts that wait |
| Docs | Yes | `development/story-vote-direction-and-phone-fit.md` ("What waits before anything is zoomed"), the design page; extended in review |
| Tests | Yes | Unit tests written first for the pure helpers; browser checks in three engines, run by hand |
| Python, dbt, naming, keys, years, match evidence, telemetry | n/a | Front end and docs only |

**Issue #1359 and #1338 "Done when":** every screen of the story fits above the bottom bar at 360 x 740 and
412 x 915, with "More on this screen" in reach (met: `story-fit` reports all screens fit for the country, Alabama,
Florida, Texas and the gun story for Alabama); the checks that passed before still pass (met, with the WebKit run
above); the docs say what waits (met).

## Test Coverage

Unit: the parts after a drawing, the wrapper that shows nothing, the height a chart fills at another width, the
flexible part's cut, the loop guard. Browser, by hand, three engines: every screen of five stories at two phone sizes,
the squares chart's frames, the Over time map, the load, a site's record, the header. Not covered: the wiring of the
rules to a real layout in a unit test; a block that mixes a registered chart with one that is not (none exists); a real
phone.

## Verdict

approve-with-nits. All four Important findings are fixed on the branch. Merge when the required checks are green on
the head commit.
