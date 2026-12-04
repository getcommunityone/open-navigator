---
pr: 1729
branch: fix/1700-site-square-opens-record
title: "fix(stories): a site's square opens its record in the page, and a link out says where it goes"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: fix(stories): a site's square opens its record in the page, and a link out says where it goes

## Summary

The PR does the buildable part of #1700: a site's square on the Sites screen opens its record in the page where it
used to open the site's source in a new tab, any link out says which host it opens, and a finger's tap is placed by
proximity. The reviewer found nothing blocking and three things to fix: a crash if the place changes while the list
of squares is open, two "Done when" lines that wait on the owner, and no test that fires a click or a key. The crash
is fixed with a tested function, the browser check now covers the keyboard and a screen reader's click, and the PR
says `Refs #1700` so the issue stays open for the owner's decision on links to registry facility pages.

## Scope of Change

- Files changed: 18 (+827 / -189) when the PR opened, 20 (+929 / -191) with the review fixes, plus this review file
- Areas touched: web_app, web_docs
- Commits: a7ffadd2 (the change), 3722bb73 (the check waits for stillness), two merges of main (which bring #1728),
  ac59c575 (the review fixes)
- Range reviewed by the subagent: `origin/main`..260056d8. The last commit was checked by the coordinator.

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | re-runs on the head commit |
| Documentation Build (Docusaurus) | re-runs on the head commit |
| Backend Tests (Python) | re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | re-runs on the head commit |
| PR conventions (linked issue) | pass |

Local, on the head commit: `npx vitest run` 144 files and 1,255 tests pass; `npx tsc --noEmit` clean; `npx eslint` on
the changed source files clean (one warning in `ChartPanel.tsx` is on main). Browser checks, by hand against dev
servers reading the live API, on Pixel 7, iPhone 13 and a 1440 x 900 desktop:

| Check | Chromium | Firefox | WebKit |
|---|---|---|---|
| `e2e/site-squares.check.mjs`, this branch | 43 checked, 0 failed | 49 checked, 0 failed | 43 checked, 0 failed |
| `e2e/site-taps.check.mjs` (the Over time map, which now shares the overlay) | 35 checked, 0 failed | 35 checked, 0 failed | 35 checked, 0 failed |
| `e2e/matrix-squares.check.mjs` (before the review fixes, which don't touch placement) | 11 checked, 0 failed | 11 checked, 0 failed | 11 checked, 0 failed |

On main (`fc3c76b5`) the first version of the site-square check failed 7 of 7 in Chromium: no record opened, and on
the desktop two new tabs opened.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. The record prints the site's served fields and nothing else; a missing
  field leaves its line out. Test records are test-only.
- Personal data, privacy and data ethics: clean. A site is a facility; no person is named.
- Destructive or bulky data changes: clean. The checks only read pages.

## Strengths

- `window.open` survives only for squares that are not site records. A site's link now opens only when the reader
  presses a link that names its host. `RecordList` and the dot strip follow the same rule.
- A tap is handled once: the square's own click stands aside for a finger, and the chart's handler takes it. Meeting
  squares that play a recording, and squares that only have a link, are unchanged. Verified by reading.
- The record and the list are one component for both screens, with the class names kept, so the Over time map's
  check ran unchanged and still passes.
- The arrow-key handler sits on the chart; the overlay is outside it, so keys in the record aren't swallowed.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **`UnitMatrixChart.tsx`, a change of place while the list is open. Fixed on the branch.** The list's rows read
   `records[i]!.d.title`, and the list is closed by an effect, one render after the data changes. A place with fewer
   squares would read past the end of the list and throw. What the overlay says is now `overlayContentFor`
   (`utils/unitMatrix.ts`), which says nothing when a square it points at is no longer drawn. Four unit tests,
   written first and seen to fail.
2. **Two "Done when" lines of #1700 wait on the owner. The PR now says `Refs #1700`.** The owner hasn't said whether
   a site's source link may point at registry facility pages, so the issue can't close. `NO_LINK_HOSTS` is where the
   answer goes. The line about a general landing page is met as written (the name is never the link, and the link
   names only its host), but the reviewer reads it as wanting a visible difference between a site's own page and a
   dataset page; that is left with the same decision. A dated comment on #1700 says what is done and what is open.
3. **No test fired a click or a key. The browser check now does.** The repository has no DOM test library (unit tests
   render static markup), so the cases went into `e2e/site-squares.check.mjs`: Enter and Space on a focused square,
   Escape giving focus back, a click with no pointer behind it, a regrouping closing the open record, and no script
   error on the page.

### 🔵 Nits / suggestions (Minor)

1. **Focus moving to the record could scroll the page. Fixed** in both charts (`preventScroll`).
2. **The phone rule and the zoomed figure.** The reviewer couldn't check that the figure `:has()` positions is the
   one the phone layout zooms. Checked in a 390 x 844 touch window: the record's box is the figure's width and starts
   at its top, and its text is 14px.
3. **Two lenient checks in the e2e.** A tap between two squares may open one of them or the list: mobile Chromium and
   WebKit move such a tap onto the nearer square before the page sees it (measured), and Firefox doesn't. The link
   check passes when a record has no link, which is right once a host is unlinked. Left as they are.
4. **The corner isn't recomputed when the window is resized** while a record is open. Left.
5. **WebKit raises a ResizeObserver notice on every story screen at load**, with no interaction. Not from this
   change; the check ignores that one notice. Follow-up: #1731.

Found by the coordinator in the browser before the PR opened, and fixed in it or before it:

- Safari's engine reports a finger's click as a mouse click, so the first version never took the touch path there. A
  tap is now told from a click by its press (`pointerdown`), which every engine reports as touch.
- In Safari's engine the squares themselves were drawn on top of each other on a phone. That is #1727, fixed in
  #1728, which this branch includes.
- The phone layout re-fits the figure for some seconds after landing; the check waits until the squares are still.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1700-site-square-opens-record`; `Refs #1700`; the issue has the four parts and dated comments; follow-ups #1726, #1727 (closed), #1731 |
| Conventional Commits | Yes | `fix(stories): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| Privacy and third-party sources | Yes | No person is named. A link out is labelled with its host and opens only when pressed; whether to link registry facility pages at all is the owner's call |
| Scope label matches filter | Yes | The chart's title still names the place; the record closes when the place or grouping changes |
| Docs | Yes | `guides/data-stories.md`: the Sites row and an entry for the record, the link rule and the touch rule |
| Tests | Yes | Unit tests for the source line, the overlay, what it says, the sites builder and the list; a browser check that fails on main and passes here in three engines, run by hand |
| Python, dbt, naming, keys, years, match evidence, telemetry | n/a | Frontend and docs only |

**Issue #1700 "Done when":** a square opens the record in the page (met); a link out shows its host and an outside
mark and opens only when pressed (met); the owner's answer on registry facility pages (open); a general landing page
says "Source: <name>" (met as written, see finding 2); a 24 x 24px touch target or a stated touch path (a tap within
12px of a square's centre opens it, and where two are in reach the list asks which).

## Test Coverage

Unit: the source line (name never the link, link text, `rel`, no link for an unlinked host), the overlay's two forms,
what it says including a stale pick, the sites builder's `source`, and the list for one to five sites. Browser, by
hand, in three engines on two phone profiles and a desktop: tap, list, choose, Escape, mouse click, Enter, Space, a
click with no pointer, regroup, no new tab, no script error. Not covered: a real phone; a change of place with the
list open in a browser (the unit test covers the function); no CI job runs the e2e checks (#1722).

## Verdict

approve-with-nits. The crash is fixed and the keyboard is checked. Merge when the required checks are green on the
head commit; #1700 stays open for the owner's decision.
