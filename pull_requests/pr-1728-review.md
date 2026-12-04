---
pr: 1728
branch: fix/1727-webkit-squares-overlap
title: "fix(stories): the square charts draw one square per place in Safari's engine on a phone"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: fix(stories): the square charts draw one square per place in Safari's engine on a phone

## Summary

The PR closes #1727: in Safari's engine, on a phone, a chart of squares collapsed into solid blocks because each
square's pixel offset was shrunk twice by the phone layout's CSS zoom. One line of placement changes: a square is now
placed by a percentage of its own box. The reviewer found nothing blocking or important and four nits; three are
fixed on the branch. The reviewer could not run the browser check, so the coordinator's runs are the evidence that it
works: it fails on main in WebKit and passes on this branch in WebKit, Chromium and Firefox.

## Scope of Change

- Files changed: 4 (+184 / -1 in the first commit, +187 / -1 with the review fixes), plus this review file
- Areas touched: web_app, web_docs
- Commits:
  - d7048314 fix(stories): the square charts draw one square per place in Safari's engine on a phone
  - 039915c4 fix(stories): a square with no size keeps a valid transform, and the check needs two squares
- Range reviewed by the subagent: merge base with `main`..d7048314. The second commit was checked by the coordinator.

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | re-runs on the head commit |
| Documentation Build (Docusaurus) | re-runs on the head commit |
| Backend Tests (Python) | re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | re-runs on the head commit |
| PR conventions (linked issue) | pass |

Local, on the head commit: `npx vitest run` 141 files and 1,235 tests pass; `npx tsc --noEmit` clean; `npx eslint` on
the changed source file clean. The browser check `e2e/matrix-squares.check.mjs`, by hand against dev servers reading
the live API, on Pixel 7, iPhone 13 and a 1440 x 900 desktop:

| | WebKit | Chromium | Firefox |
|---|---|---|---|
| main (`530030cd`) | 11 checked, 2 failed (132 pairs of squares overlap on each phone profile) | 11 checked, 2 failed (2 pairs on Pixel 7, 9 pairs on iPhone 13) | 11 checked, 0 failed |
| this branch | 11 checked, 0 failed | 11 checked, 0 failed | 11 checked, 0 failed |

Both rows use the final check, which waits until the squares have stopped moving. On this branch the squares were seen
moving after a regrouping in all three engines. Chromium's failures on main are a second fault the same line cures: a
few squares came to rest on top of others after the phone layout re-fitted the figure.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. Nothing printed changes; the test's records are test-only.
- Personal data, privacy and data ethics: clean.
- Destructive or bulky data changes: clean. The check only reads pages.

## Strengths

- The cause was measured before the fix (the same squares at 15.4px apart in two engines and 8.5px in the third), and
  the fix removes the thing the engines disagree on, a CSS length, where a second fix would have papered over it.
- Nothing else depends on how a square is placed. The stylesheet's rules for `.sc-sq` transition `transform` and never
  set `transform-origin` or `transform-box`; the one rule that sets `transform: none` (squares not yet revealed, under
  reduced motion) loses to the inline style as it did before. The box flight reads `getBoundingClientRect`, which is
  the drawn box either way. Verified by reading.
- `fill-box` is the rect's own box: a stroke (the outlined "no data" squares) or a focus outline doesn't change it, and
  a square's width and height are both its size, so the percentages are exact.
- An alternative was tried and its cost stated: the svg's `transform` attribute placed the squares correctly, but
  WebKit stopped sliding them on a regrouping.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

1. **`UnitMatrixChart.tsx`, a square with no size. Fixed on the branch.** The layout pads squares it has no room for
   with size 0 (`unitMatrix.ts`), which gave `translate(NaN%, NaN%)`. The browser dropped it, so nothing looked wrong,
   but the markup was invalid. Such a square now has no transform.
2. **`e2e/matrix-squares.check.mjs`, one square. Fixed on the branch.** A chart with one square passed the overlap
   check trivially. The check now fails unless there are two or more.
3. **The docs said "on an iPhone". Fixed on the branch.** The measurement was Playwright's WebKit build with phone
   profiles. The paragraph now says so.
4. **Whether the squares slide is printed, not checked.** Left as is: sampling a move in flight would make the check
   flaky. It was seen in all three engines, and the rule that stops it under reduced motion is untouched.
5. **The unit test's loops** would pass on an empty list; the test before them requires three squares. No change.
6. **The check measured after a fixed two seconds. Fixed on the branch (found by the coordinator).** The phone layout
   re-fits the figure a few times after landing, and the squares slide each time, for up to about nine seconds in
   WebKit here. The check now waits until the squares have been still for a second. The numbers above were re-run
   with it.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1727-webkit-squares-overlap`; `Closes #1727`; the issue has the four parts and the measurements |
| Conventional Commits | Yes | `fix(stories): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| Docs | Yes | `guides/data-stories.md`, the unit matrix paragraph: "Where a square is drawn" |
| Tests | Yes | A unit test that fails on main's placement; a browser check that fails on main in WebKit and passes here in three engines, run by hand |
| Scope label, match evidence, Python, dbt, naming, keys, years, telemetry | n/a | One line of drawing code |

**Issue #1727 "Done when":** no overlap and every square inside the chart on both phone profiles in three engines
(met); the squares slide on a regrouping (seen in three engines) and reduced motion is untouched (by reading); a unit
test fails on a pixel transform (met); the browser check exists, fails on main in WebKit and passes here (met); the
docs say how squares are placed and why (met).

## Test Coverage

Unit: a square is placed by a percentage, never by pixels, and the second square is more than one width from the
first. Browser, by hand: Oregon's Sites screen (56 squares) on two phone profiles and a desktop in three engines,
before and after a regrouping on the desktop. Not covered: a real iPhone; the other square charts (they share the one
line); reduced motion in a browser; no CI job runs the e2e checks (#1722).

## Verdict

approve-with-nits. Merge when the required checks are green on the head commit.
