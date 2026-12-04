---
pr: 1740
branch: fix/1731-chart-settles-on-phone
title: "fix(stories): a chart is laid out at its real width from the first paint, and squares slide only on regrouping"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: fix(stories): a chart is laid out at its real width from the first paint, and squares slide only on regrouping

## Summary

The PR fixes two of the three causes of #1731 (a chart that keeps re-laying itself out for seconds after a phone
screen opens): the chart is no longer first drawn at a 540 fallback width, and its squares no longer slide for a
change of width. The third cause, the phone layout choosing its zoom more than once, is left open, and the PR says
`Refs #1731`. The reviewer traced the hook and the slide logic and found no defect. Its one finding that mattered was
in the docs: the page said the browser check enforces two measures that it only reports. That is corrected.

## Scope of Change

- Files changed: 7 (+181 / -8) when the PR opened, 7 (+189 / -8) with the review fixes, plus this review file
- Areas touched: web_app, web_docs
- Commits (apart from a merge of main): the first build; a commit that splits the check into what it enforces and what
  it reports; 5a23ec49 (the review's docs and comment fixes)
- Range reviewed by the subagent: merge base with `main`..72da0558. The last commit was checked by the coordinator.

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | re-runs on the head commit |
| Documentation Build (Docusaurus) | re-runs on the head commit |
| Backend Tests (Python) | re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | re-runs on the head commit |
| PR conventions (linked issue) | pass |

Local, on the head commit: `npx vitest run` 149 files and 1,313 tests pass, with no React warning about
`useLayoutEffect` in the static renders; `npx tsc --noEmit` clean; `npx eslint` on the changed files clean. The browser
check `e2e/matrix-squares.check.mjs`, by hand against dev servers reading the live API:

| | Chromium | Firefox | WebKit |
|---|---|---|---|
| main (`1d85e933`) | 15 checked, 4 failed (drawn at 540, and squares sliding without a regrouping, on both phone profiles) | not run | not run |
| this branch | 15 checked, 0 failed | 15 checked, 0 failed | 15 checked, 0 failed |

Printed by the same runs, not enforced (the part of #1731 still open): on the Pixel 7 profile the chart was laid out at
340, 567, 466, then 523 wide in Chromium (340, 479, 531 in Firefox; 340, 548 in WebKit); the last placement came 0.4 to
1.9 seconds after the first draw in Chromium and Firefox and about 2.4 to 2.5 seconds after it in WebKit. No
regression: `e2e/site-squares.check.mjs` 43 checked, 0 failed (Chromium and WebKit), `e2e/site-taps.check.mjs` 35
checked, 0 failed, `e2e/story-deep-link.check.mjs` 36 checked, 0 failed. Regrouping still slides the squares in all
three engines.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. No figure or text changes; only when and how a chart is laid out.
- Personal data, privacy and data ethics: clean.
- Destructive or bulky data changes: clean.

## Strengths

- The causes were traced on main first, frame by frame, and each change answers one of them.
- First paint, traced: the callback ref, the layout effect's read and the state update all run inside the commit, so
  React re-renders before the browser paints. No frame at the fallback is painted when the host has a real width.
- The last real width is kept per hook instance: a chart that is hidden for a moment keeps its width, and another chart
  does not inherit it. A fallback of 0 (the county map) and of 640 behave as before.
- The slide is a pure decision (`shouldSlide`) with the previous grouping and width written after commit, which is
  safe under strict mode. A change of width in the middle of a slide places the squares at once.
- The squares are still placed by a percentage transform with `transform-box: fill-box` (#1727); no pixel transform
  came back. Reduced motion and the entrance fade are unchanged.
- The recorder is light (a few boxes per frame, no cloning, no text), is installed before navigation, fails outright
  when it recorded nothing, and stops before the regrouping step so a regroup slide can't be miscounted.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **The docs said the check enforces what it only reports. Fixed on the branch.**
   `development/story-vote-direction-and-phone-fit.md` said the check fails on more than two widths and on squares
   still moving after two seconds. Those two fail only with `--strict`, and are what #1731 still has open. The same
   section said one width-driven layout is left; three or four were measured on a Pixel 7 profile. The page now says
   both as they are.
2. **Nothing unit-tests the wiring.** The pure functions are tested; that the hook measures before the first paint, and
   that the slide class is applied on a regroup only, are covered by the browser check alone. The repository has no DOM
   test library (unit tests render static markup). Accepted; the browser check fails on main for both.

### 🔵 Nits / suggestions (Minor)

1. **"Held for 1200ms" was not what the code does.** There is no timer: the slide class stays until the next render
   after that time. Harmless, because a render for a change of width computes no slide and takes the class off in the
   same pass. The comment now says so. Fixed.
2. **A chart that mounts inside a hidden block** and never had a real width still draws at the fallback until its
   observer fires. That is the hook's stated contract, and the browser check would catch it on a phone. Left.
3. **The check compares the chart's widths with every host width seen, not frame by frame.** A 540 frame could only
   pass if the host were also 540 wide at another moment, which a 393 or 412px phone profile can't be. Left.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1731-chart-settles-on-phone`; `Refs #1731`, which stays open; two dated comments on the issue hold the trace and what remains |
| Conventional Commits | Yes | `fix(stories): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| Docs | Yes | `development/story-vote-direction-and-phone-fit.md`, corrected in review |
| Tests | Yes | Unit tests for the width decision and the slide decision; the browser check fails on main and passes here in three engines, run by hand |
| Scope label, match evidence, Python, dbt, naming, keys, years, telemetry | n/a | Layout timing only |

**Issue #1731 "Done when":** no ResizeObserver notice on load (open: not addressed here); squares at rest within two
seconds of landing in all three engines (open: met in Chromium and Firefox from the first draw, not in WebKit); the
site-square check no longer needs to ignore the notice (open); the phone-fit page says how the fit and the chart's
width are kept from chasing each other (met, including what is still open).

## Test Coverage

Unit: a real reading wins, a reading of 0 keeps the last real width, no host gives the fallback; a grouping change at
the same width slides, a width change and the first draw do not. Browser, by hand, three engines, two phone profiles:
the widths the chart was drawn at on every frame, any square moving without a regrouping, and the regroup slide on a
desktop. Not covered: the other charts that use the width hook in a browser (timeline, dumbbell, local actions, the
county map); a real phone.

## Verdict

approve-with-nits. Merge when the required checks are green on the head commit; #1731 stays open for the phone
layout's zoom.
