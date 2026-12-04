---
pr: 1758
branch: fix/1731-phone-fit-settles-once
title: "fix(stories): on a phone a chart is painted once, in its final place, and the linked screen is in view from the first frame"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: fix(stories): on a phone a chart is painted once, in its final place, and the linked screen is in view from the first frame

## Summary

The PR is the rest of #1731. On a phone a story's chart is now painted at its final zoom and width in the first frame
that shows it, the screen a link names is the one in view from the first frame, and Safari's engine no longer raises its
ResizeObserver notice on a story. The reviewer read the hooks and the checks and found nothing blocking. Its three
findings that mattered were about proof, not behaviour: the docs claimed slightly more than the checks show, and two
checks could pass too easily. All three are fixed on the branch, with two small faults in the fit.

## Scope of Change

- Files changed: 28 (+713 / -89) when the PR opened, 28 (+822 / -151) with the review fixes (most of the added lines
  there are a block of the fit re-indented inside a `try`), plus this review file
- Areas touched: web_app, web_docs
- Commits (apart from merges of main and the bot's review file): b5f6656b (the change), 4ab6c0aa (the design page),
  9eff61a5 (the review's fixes)
- Range reviewed by the subagent: merge base with `main`..4ab6c0aa, `web_app` and `web_docs` only. The last commit was
  checked by the coordinator.

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | re-runs on the head commit |
| Documentation Build (Docusaurus) | re-runs on the head commit |
| Backend Tests (Python) | re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | re-runs on the head commit |
| PR conventions (linked issue) | re-runs on the head commit |

Local, on the head commit: `npx vitest run` 153 files and 1,336 tests pass; `npx tsc --noEmit` clean; `npx eslint` on
the changed files shows the four warnings main has (three in `ActiveScreen.tsx`, one in `DataStory.tsx`) and no others.

Browser checks, by hand, against the live API, with the checks as they stand on the head commit. The branch was measured
on a production build (`vite build`, `vite preview`), main on a dev server.

| Check | main (`917a3050`) | this branch |
|---|---|---|
| `matrix-squares` Chromium | 19 checked, 2 failed: on the Pixel 7 profile five new widths with no change of the headline, still moving 3.4s after the first draw | 19 checked, 0 failed |
| `matrix-squares` Firefox | not run | 19 checked, 0 failed |
| `matrix-squares` WebKit | not run | 19 checked, 0 failed |
| `story-load-steady` Chromium | 20 checked, 8 failed | 20 checked, 0 failed |
| `story-load-steady` Firefox | not run | 20 checked, 0 failed |
| `story-load-steady` WebKit | 20 checked, 10 failed, the ResizeObserver notice among them | 20 checked, 0 failed |

On the branch every phone run painted the chart at one width with no movement after its first frame, except one Chromium
run on the Pixel 7 profile: 500 wide, then 523 wide 0.8 seconds later, after the headline above grew a line (#1756).
Before the review's fixes the same checks were run more often: `matrix-squares` passed in 6 of 6 Chromium runs.

No regression, measured before the review's fixes on the same build: `site-squares` 43 checked, 0 failed (Chromium and
WebKit) and 49, 0 (Firefox), now with the ResizeObserver notice counted as an error; `site-taps` 35, 0;
`story-deep-link` 36, 0; `state-view` 47, 0 (Chromium and WebKit). `story-fit` reports 19 screens that don't fit against
20 on main, the same older faults (#1359). The notice itself: one per desktop load on each of four screens on main in
WebKit, none on the branch in two runs of four screens, desktop and phone.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. No figure or text is added to a served path; the numbers in comments and docs
  are measurements.
- Personal data, privacy and data ethics: clean.
- Destructive or bulky data changes: clean. Front-end code, check scripts and docs only.

## Strengths

- Each cause was found by tracing, not guessed: the phone fit's decisions frame by frame, the story's active screen on
  every render, and, for the notice, the document's height around every observer callback (which named the second
  observer, after deferring the first had not been enough).
- The render-phase update of the screen in view cannot loop: `screens` is memoized on the screens' key in both pages, and
  the landing effect still makes every decision it made before (a jump in progress, the address, the old screen, the first
  screen). A change of place and a linked screen that drops out end where they did before.
- Every reader of the store was changed to the screen's id, and they pass the same ids the page stores. A story with no
  store (`TopicStory`) falls back to its prop as before.
- The zoom search fails safe when its assumption doesn't hold: it only ever returns a zoom it tested, or the smallest.
- The redraw the fit asks for runs in a microtask, so `flushSync` is never called while React renders or commits, and it
  is guarded against a screen that has gone.
- Observing the headline cannot feed back: the fit never hides or resizes the headline's block.
- The recorder in `matrix-squares` reads at the last step before paint. Two simpler places to read were tried and are
  documented as wrong: one saw states before the page's own callbacks, the other states a later task had already changed.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking): all fixed on the branch

1. **The docs claimed more than the code and the checks show.** The phone-fit page said nothing moves after the chart's
   first frame, and further down described the case where it does (the headline arriving late, #1756). It said that case
   was seen in Firefox; a later run showed it in Chromium too. The design page said both recording checks read just
   before paint; only `matrix-squares` does. The zoom search costs about eight layouts, not six. All four are corrected.
2. **`matrix-squares.check.mjs` let any change of the headline buy any extra width.** The rule was "one width, plus one
   for each change of the headline's height", whatever its timing. A regression that chose a zoom twice would pass in a
   run where the headline happened to change. A new width is now accepted only when the headline's height changed in
   the same frame or one of the three before it, one width for one change. Main fails the new rule.
3. **`story-load-steady.check.mjs` could pass without the thing it guards against happening.** With a place whose story
   drops no screen, nothing in it was tested. It now fails unless a screen dropped out while it watched. It also counted
   the linked screen's element once per animation frame, so two rebuilds inside one frame were one; elements are now
   counted as they are added.

### 🔵 Nits / suggestions (Minor)

1. **"More" could show with nothing behind it.** A figure up to half a pixel too tall was sent to the zoom search, which
   answered 1, and the fit then marked it zoomed and hidden. A block that fits within that half pixel is now left as it
   is. Fixed.
2. **The hold on a chart's height had no `finally`.** An exception while measuring would have left an inline height on
   the chart until the next measure. The hold now comes off in a `finally`. Fixed.
3. **The chart registers with the fit when its records, grouping or kind change.** If its `<svg>` first appeared for
   another reason it would not be registered, and the fit would treat it as an ordinary block, as before this PR. The
   `<svg>` is rendered whenever the chart is, so no path leads there today. Left.
4. **Older than this PR: the scroller keeps the elements it found until the layout mode or the number of screens
   changes.** A change of the set of screens that keeps their count leaves it with stale elements. Before this PR all of
   them were stale in that case; now, on a phone, only the swapped ones. Filed as #1759.

Found by the coordinator in the browser before the review:

- With the story's faults fixed, the fit still chose 0.61 from the old drawing and would have jumped later, at a timer
  boundary. That is what the chart's height function and the zoom search are for.
- In WebKit each step of "zoom, then the chart reads its width, then redraws" cost one slow frame. The chart now redraws
  in the frame the zoom is set.
- The fit read its room before holding the charts' heights, and the room can depend on them: Firefox chose 0.64 and then
  0.63 for the same screen. The hold now comes first.
- A first version of the recorder reported a frame that was never painted, once in five runs.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1731-phone-fit-settles-once`; `Closes #1731`; a dated comment on the issue holds the trace; follow-ups #1756, #1757, #1759; a dated comment on #1359 |
| Conventional Commits | Yes | `fix(stories): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| Scope label matches filter | Yes | Improved: the bar and the screen in view no longer name a neighbouring screen while the story loads |
| Docs | Yes | `development/story-vote-direction-and-phone-fit.md` and the design page, corrected in review |
| Tests | Yes | Unit tests for the kept screen, the list's key, the store, the zoom search, the height registry and the chart's height at a width, each seen to fail first where it could; two browser checks that fail on main and pass here in three engines, run by hand |
| Python, dbt, naming, keys, years, match evidence, telemetry | n/a | Front end and docs only |

**Issue #1731 "Done when":** no ResizeObserver notice on load in WebKit, Chromium or Firefox (met; `story-load-steady`
fails on one, and passes in three engines); the Sites screen's squares at rest within two seconds on a 390 x 844 phone in
all three engines (met: the iPhone 13 profile is 390 x 844, and the squares do not move after the first frame that shows
them; the check times from that frame, since it cannot see "landing"); `site-squares.check.mjs` no longer ignores the
notice (met); the phone-fit page says how the fit and the chart's width are kept from chasing each other (met).

## Test Coverage

Unit: the kept screen (a screen before it drops, one after it, itself, no list yet); the list's key in each layout; the
store by id; the zoom search (fits as it is, a threshold, too tall at the smallest, the number and range of tries); the
height registry (register, withdraw, register again, redraw hook); the chart's height at a width. Browser, by hand,
three engines, two phone profiles and a desktop. Not covered: the hooks' wiring in a unit test (the repository has no
DOM test library; the browser checks cover it); the topic stories in a browser (they share the hooks); other charts that
draw from their width (they are measured as before); a real iPhone. WebKit here is Playwright's build on Linux with
software rendering.

## Verdict

approve-with-nits. The three Important findings and two of the nits are fixed on the branch. Merge when the required
checks are green on the head commit.
