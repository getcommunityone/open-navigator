---
pr: 1725
branch: fix/1699-site-taps-pick-and-show
title: "fix(stories): a tap on the Over time map picks the site aimed at and shows its record in view"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: fix(stories): a tap on the Over time map picks the site aimed at and shows its record in view

## Summary

The PR closes #1699: a tap on the Over time map now finds every site within 12 screen px, opens the one site or a
list to choose from, and shows the record in view with focus in it. The reviewer found nothing blocking and three
things to fix: the tap's choice was tested only through a helper, and two sentences in the docs claimed more than the
code does. Running the browser check in a second engine then found a real fault the review had only suspected: in a
phone-sized Firefox window a tap was placed a fifth of the map away. All four are fixed on the branch, and the check
now passes in Chromium, Firefox and WebKit.

## Scope of Change

- Files changed: 7 (+497 / -34 in the first commit, +639 / -34 with the review fixes), plus this review file
- Areas touched: web_app, web_docs
- Commits:
  - 9a051054 fix(stories): a tap on the Over time map picks the site aimed at and shows its record in view
  - 49509468 fix(stories): the tap is placed from the map's box, and its choice is one tested function
- Range reviewed by the subagent: merge base with `main`..9a051054. The second commit was checked by the coordinator.

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | re-runs on the head commit |
| Documentation Build (Docusaurus) | re-runs on the head commit |
| Backend Tests (Python) | re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | re-runs on the head commit |
| PR conventions (linked issue) | pass |

Local, on the head commit: `npx vitest run` 140 files and 1,231 tests pass; `npx tsc --noEmit` clean; `npx eslint` on
the changed source files clean. The browser check `e2e/site-taps.check.mjs`, by hand against dev servers reading the
live API: on unmodified main (Chromium) 17 checked, 14 failed; on this branch 35 checked, 0 failed in each of
Chromium, Firefox and WebKit.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. The record prints the site's own fields and its source; the list prints
  site names and statuses. The numbers in the tests are test-only shapes.
- Personal data, privacy and data ethics: clean. A site is a facility; its record names an operator or owner
  organization, never a person.
- Destructive or bulky data changes: clean. The check only reads pages.

## Strengths

- The tap is handled for the whole map, so reaching a site no longer depends on a finger landing on a dot 2 to 4px
  wide. The choice among overlapping sites is explicit and is the reader's.
- The overlay's clicks can't reach the map's handler (it is outside the svg), Enter on a dot is handled once, and the
  effects that close the record on a new year, Play or new data are in the right order. Verified by reading.
- The first version's fault (the handler sat on the dots, and the invisible 24px circles were hit at about 5px) was
  found in a touch browser before the first commit, and the PR says so.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **In a phone-sized Firefox window a tap opened nothing, or one site out of a cluster. Fixed on the branch.** Found
   by running the check in Firefox: 4 of 16 checks failed, all in the phone-sized window. Under the phone layout's CSS
   zoom Firefox reports `getScreenCTM()` in zoomed units: the site drawn at (154.4, 592.8) on screen is at
   (56.09, 158.99) in the map's units, and the matrix put the pointer at (44.5, 126.4). The pointer is now placed from
   the svg's box and its viewBox (`pointerInViewBox`, with unit tests that include those measured numbers). The check
   passes 35 of 35 in Chromium, Firefox and WebKit.
2. **The tap's choice was tested only through `sitesNear`. Fixed on the branch.** Nothing would have failed if the
   handler had gone back to opening the top dot. The choice is now `tapOutcome`, a pure function with six tests: one
   site, several (nearest first, never the top one alone), the 24px edge, none, a dot hit with no position, and a
   screen reader's click.
3. **The docs said the keyboard reaches each dot. Fixed on the branch, follow-up filed.** That holds in a state or
   city story only: nationally the dots are not in the tab order, as before this PR. The sentence now says so, and the
   missing path is #1726.
4. **The docs said Escape closes the record, not the story. Fixed on the branch.** That holds while focus is in the
   record, which is the rule the count lists already follow (`data-keeps-escape`). The sentence now says both halves.

### 🔵 Nits / suggestions (Minor)

1. **`closeOverlay` moved focus to the dot on any close. Fixed.** A tap on empty map now leaves focus alone, and
   returning focus never scrolls the page.
2. **A click with no pointer behind it. Fixed.** A screen reader's click reports a position that means nothing; it now
   opens the dot it was sent to (`e.detail === 0`).
3. **The shadow was clipped by the scrolling box, and Close was 18px for a mouse. Fixed.** The shadow is on the box
   that scrolls; Close is 24px for a mouse and 44px on touch.
4. **`e2e/site-taps.check.mjs`. Fixed.** A site's name is read up to the last ": " of its label, so a name holding a
   colon doesn't fail the check. A tap 10px from a lone site is checked where the site has 23px to itself (the
   24px edge). `--browser` takes chromium, firefox or webkit.
5. **On a phone the record covers the year controls, which stay in the tab order under it.** Left as is: they still
   work, and moving the year closes the record.
6. **When the year changes, the record is removed while it may hold focus.** Left as is: the year is changed from a
   control, which then has focus.
7. **Corner choice and letterboxing.** No effect: the map is drawn centred, so which half a point is in doesn't
   change, and `pickCardCorner` only asks which half.
8. **`initialPicked`** shows a record in a static render only; on mount the effects clear it. The prop's comment now
   says so. The app never passes it.
9. **A list of dozens of sites** (about 35 around Hillsboro and Portland) scrolls inside the figure. Acceptable; a
   larger map on a phone would thin the clusters (#1724).

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1699-site-taps-pick-and-show`; `Closes #1699`; the issue has the four parts and a dated comment with the measurements; follow-ups #1724 and #1726 |
| Conventional Commits | Yes | `fix(stories): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| Scope label matches filter | Yes | The map's title and caption still name the place and year; the record closes when either changes |
| Privacy and third-party sources | Yes | No person is named. The source link is the one already served; it now says where it goes. Whether to link registry facility pages at all is the owner's call, #1700 |
| Docs | Yes | `guides/data-stories.md`, "Data centers over time": a "Tapping a site" entry |
| Tests | Yes | Unit tests for `sitesNear`, `tapOutcome`, `pointerInViewBox`, the source link and where the record is drawn; an e2e check that fails on main and passes here in three engines, run by hand |
| Python, dbt, naming, keys, years, match evidence, telemetry | n/a | Frontend and docs only |

**Issue #1699 "Done when":** a tap on several sites opens a list by name (met); a 24 x 24px target by touch and the
keyboard as before (met; the national keyboard gap is older, #1726); the record in view with focus in it (met); the
source named and the link says it leaves (met); a test covers the choice among overlapping sites (met).

## Test Coverage

Unit: the reach in screen px at several scales, the choice a tap makes, the pointer's place from the box and viewBox,
the link text, and that the record is drawn inside the figure. Browser, by hand: a lone site and the densest cluster
in Oregon on Pixel 7, iPhone 13 and a 1440 x 900 desktop, in Chromium, Firefox and WebKit (Firefox has no phone
emulation, so there the phone profiles are a phone-sized touch window). Not covered: a real phone; the national story
in the browser check; Escape after focus has left the record; no CI job runs the e2e checks (#1722).

## Verdict

approve-with-nits. The four Important findings are fixed on the branch. Merge when the required checks are green on
the head commit.
