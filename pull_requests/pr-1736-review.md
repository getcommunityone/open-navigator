---
pr: 1736
branch: fix/1708-state-view-loading-key
title: "fix(stories): a state's view shows it is loading, keeps its key in view and sets national numbers apart"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: two read-only subagent passes (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: fix(stories): a state's view shows it is loading, keeps its key in view and sets national numbers apart

## Summary

The PR closes #1708: on the data center story's Overview, a state's view now says it is loading, keeps the map's key on
screen at laptop height, and holds only the state's own numbers in its list. The first review pass said
**request-changes**: while a place loaded, the last place's question line and scope note still showed, the title bar had
lost its place control, and a failed request could read as "no records". All of that is fixed on the branch. A second
pass on the fix commit found every finding resolved and nothing new that blocks, and gave approve-with-nits, which is the
verdict here.

## Scope of Change

- Files changed: 12 (+460 / -23) when the PR opened, 12 (+574 / -33) with the review fixes, plus this review file
- Areas touched: web_app, web_docs
- Commits (apart from merges of main): the first build, bc94781f (the title bar while loading; the check times the page
  by its own clock), two docs commits, and 07c8d101 (the first review's fixes)
- Ranges reviewed: first pass, merge base with `main`..7fe1e070; second pass, commit 07c8d101 and the whole diff

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | re-runs on the head commit |
| Documentation Build (Docusaurus) | re-runs on the head commit |
| Backend Tests (Python) | re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | re-runs on the head commit |
| PR conventions (linked issue) | pass |

Local, on the head commit: `npx vitest run` 147 files and 1,295 tests pass; `npx tsc --noEmit` clean; `npx eslint` on
the changed files: no errors (one warning in `DataStory.tsx` is on main). The browser check
`e2e/state-view.check.mjs`, by hand against dev servers reading the live API, at 1694 x 766 and 1440 x 900:

| | Chromium | Firefox | WebKit |
|---|---|---|---|
| main (`7e69d120`) | 45 checked, 12 failed | not run | not run |
| this branch | 47 checked, 0 failed | 47 checked, 0 failed | 47 checked, 0 failed |

The page followed the address 0.4 to 0.9 seconds after it changed, in all three engines, by the page's own clock.
Neighbouring checks on the branch: `e2e/story-deep-link.check.mjs` 36 checked, 0 failed;
`e2e/phone-overview-map.check.mjs` fails the same three items on main and here (#1722).

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. The change removes wrong statements: the last place's numbers under a new
  address, and "no records" for a place that is loading or whose request failed. No figure is added; `splitHeroPoints`
  only moves served points, and its number helper leaves a zero out.
- Personal data, privacy and data ethics: clean.
- Destructive or bulky data changes: clean.

## Strengths

- Each fault was re-measured on main before the build, and the check fails on main for each of them.
- The states of a place are decided in one function used by the page (`placePhase`: pending, failed, loaded), and only
  a loaded place can be said to have none.
- The key moves by drawing order alone; nothing is transformed, and the phone layout is untouched.
- The check times the page with a recorder inside the page. Two earlier forms of it were wrong and are documented: a
  poll from outside timed the poll, and a recorder that cloned the screen on every frame added seconds in WebKit.
- The lag after an address change is explained, not assumed: react-router 7 applies a navigation as a React transition
  (confirmed in the installed 7.18.2: the history listener wraps its state update in `React.startTransition`).

## Findings

### 🔴 Blocking (Critical): both fixed on the branch, confirmed by the second pass

1. **The last place's wording stood under "Loading Texas…".** The Overview still got the previous place's question
   line ("Should Alabama allow…"), what was said there and its statement, because only the lead was cleared. While a
   place is pending these are now left out. The check's state-to-state case fails if anything still names the place
   just left.
2. **No place control while a place loaded.** The loading title was a plain string, the scope bar skips its own
   control when a heading is given, and the lead was empty, so the reader could not change place or back out. The
   pending title keeps the control: "Loading [Texas ▾]…". The check requires it.

### 🟡 Should fix (Important): all fixed on the branch, confirmed by the second pass

3. **A failed request read as "no records".** With the meeting counts in error and other charts loaded, the Overview
   said "No meeting records are available for this place." It now says "The records could not be loaded right now."
   A unit test and the check's refused-request case cover it.
4. **`placePhase` was unused, and the docs said it made the decision.** It is now what `screenTextRaw` decides by, with
   a `failed` state, and the docs describe it as it is.
5. **The scope note described the last place while pending.** Left out while pending.
6. **The check.** Its budget for the address leading the page now names its cause and the measured times; it adds the
   question line, the scope note, the title's place control, a change from one state to another and a refused request;
   each "never says" check is paired with an arrival check, so none passes on an empty record.

### 🔵 Nits / suggestions (Minor)

1. **When only the meeting counts fail, the Overview hides counts that did load.** Intended: the headline is built from
   the meeting counts. Left.
2. **`SentenceHeading` keys its parts by position**, so the place control may be mounted again when the title switches
   between its loading form and its normal one, which clears a half-typed search in it. The open state lives in the
   page, so the dialog stays open. Left.
3. **In the document the key still follows the map**; only the drawing order changed. The map's own label and data
   table name every colour. A comment says so. Left.
4. **`100svh` without a fallback.** A `vh` line now comes first. Fixed.

Found by the coordinator in the browser:

- For about 0.7 seconds the title bar kept "America hates data centers" over a screen that read "Loading Texas…".
  Fixed before the first review.
- Only the Overview's panel is keyed on the pending place now, so the other screens are not drawn again for it.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1708-state-view-loading-key`; `Closes #1708`; a dated comment on the issue holds the re-measurement |
| Conventional Commits | Yes | `fix(stories): ...` with the co-author trailer |
| Scope label matches filter | Yes | The point of the change. The address may lead the page by one transition (0.4 to 0.9s), during which the last place's label and numbers stand together; after it nothing of the last place shows |
| No fabricated data | Yes | Scan clean |
| Docs | Yes | `guides/data-stories.md`, "A state's view while it loads, and the key in view"; the design page marks #1708 built |
| Tests | Yes | Unit tests for the phase, the Overview text (loading, failed, none) and the split of points; a browser check that fails on main and passes here in three engines, run by hand |
| Python, dbt, naming, keys, years, match evidence, telemetry | n/a | Frontend and docs only |

**Issue #1708 "Done when":** while a state loads the map area is a skeleton with "Loading <state>" and no stale
national figure (met, in the headline, title, points, question and note); at 766px tall the key is in view with the map
on the national and the state view (met, measured); a point that falls back to the country is set apart under "Across
the U.S." (met).

## Test Coverage

Unit: pending, failed and loaded; the Overview's text for a loading place, a failed request and a place with none; the
split of a state's points from the country's. Browser, by hand, three engines, two window sizes: the key with the map
(national and Texas), the country to Texas, Texas to Alabama, a refused request. Not covered: a phone (the CSS applies
from 768px wide and the phone layout is unchanged); a city scope; a screen reader.

## Verdict

approve-with-nits. Both Blocking findings and the four Important ones are fixed on the branch and were confirmed by a
second review pass. Merge when the required checks are green on the head commit.
