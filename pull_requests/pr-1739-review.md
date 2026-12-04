---
pr: 1739
branch: feat/1691-hover-card-counts
title: "feat(stories): the map's hover card shows the state's counts beside the quote"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: feat(stories): the map's hover card shows the state's counts beside the quote

## Summary

The PR closes #1691: on the home map and the story's Overview map, the hover card (and the card a keyboard user gets)
opens with the state's counts, in the same sentence as the line under the map, and a state with meetings and no quote
gets a card. The reviewer traced both call sites and found no way for the card's line and the map's line to differ,
and no sentence that prints a zero. It found nothing blocking and two things worth fixing: a line that read as a
contradiction, now that the card opens with it, and a card that could open with "no meetings on record" above a real
quote. Both are fixed on the branch with tests written first.

## Scope of Change

- Files changed: 11 (+401 / -68) when the PR opened, 11 (+456 / -69) with the review fixes, plus this review file
- Areas touched: web_app, web_docs
- Commits (apart from merges of main): the first build; f3446137 (the counts printed once on the Overview; the check
  counts only our own API); a docs commit; dfe53ec7 (the review's fixes)
- Range reviewed by the subagent: merge base with `main`..9a12bd34. The last commit was checked by the coordinator.

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | re-runs on the head commit |
| Documentation Build (Docusaurus) | re-runs on the head commit |
| Backend Tests (Python) | re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | re-runs on the head commit |
| PR conventions (linked issue) | pass |

Local, on the head commit: `npx vitest run` 148 files and 1,306 tests pass; `npx tsc --noEmit` clean; `npx eslint` on
the changed files: no errors and no warning that isn't on main. The browser check `e2e/hover-counts.check.mjs`, by
hand against dev servers reading the live API, desktop 1440 x 900, on the home page and the story's Overview:

| | Chromium | Firefox | WebKit |
|---|---|---|---|
| main, first version of the check | 12 of 14 pass (no state shows a counts line) | not run | not run |
| this branch, final check | 28 of 28 pass | 28 of 28 pass | 28 of 28 pass |

`e2e/map-taps.check.mjs`, which reads the same card: 20 ok and 8 FAIL here, the identical eight as on main (#1722).

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. The card's line is built from the counts the map already holds, by the one
  function that words the line under the map; nothing is fetched, summed or estimated in the card; an empty side is
  left out, so no zero is stated.
- Personal data, privacy and data ethics: clean. The speaker line is untouched.
- Destructive or bulky data changes: clean.

## Strengths

- One function, `stateCountsLine`, words the line under the map, the keyboard's announcement and the card, so they
  cannot disagree. The topic stories, which pass their own position words, go through the same path.
- The card with no quote was traced: no blockquote, no chips (so no "Role not on record" on a card with no speaker), no
  play control, and no label built from a missing quote.
- Screen readers still get the state's sentence: the keyboard hook announces it in its own polite region. The line
  taken out of sight on the Overview is not the only text, and in the card the counts come before the quote.
- Nothing asserts the Overview's old wording ("N meetings; …"), so the change of that line to the shared sentence
  breaks no test or script.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **A line that read as a contradiction. Fixed on the branch.** A state with meetings, no speakers counted by hand and
   a reading of the meeting printed "…; no stance on record. The public mostly opposed in 1 meeting." (Alaska today).
   The wording is main's, but the card now opens with it. The two halves are different measures. With a reading to
   state, the line no longer says there is no stance on record. Test written first.
2. **A card could open with "no meetings on record" above a real quote. Fixed on the branch.** If a quote exists for a
   state the counts don't cover, the card showed that line over a meeting's own words. No such state is in today's
   data. `cardCountsLine` gives a card no counts line when no meeting is counted, and the Overview hides the line under
   the map only when the card carries it. Tests written first.

### 🔵 Nits / suggestions (Minor)

1. **A capital after the semicolon** ("; In 3 meetings where the public spoke…") in the topic stories' line. Fixed:
   lower case there.
2. **The check could skip a state with meetings and no card.** It now fails when a hovered state whose line counts
   meetings shows no card. Fixed.
3. **The Overview map's subject is written into its file** ("a data center"). It is only used by this story. Left.
4. **The two call sites have no unit test of their own**; the browser check covers them, by hand. Left, with the
   helper's tests covering every branch of the sentence.
5. **When the pointer leaves a state the line under the map comes back as the card goes.** The card already came and
   went in that place before this change. Left.

Found by the coordinator in the browser before the review:

- On the story's Overview the card sits right under the line with the same counts, so the sentence was printed twice
  and the taller card was cut off by a 900px window. The line is now taken out of sight while its card shows; the card
  fits a 900px window (on main it is cut by 16px). At 766px tall it is still partly below the window, as on main:
  #1738.
- The check tabbed to the map's svg, which is not the keyboard stop, and counted YouTube's player pings as requests to
  our API. Both corrected.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/1691-hover-card-counts`; `Closes #1691`; follow-ups #1737 and #1738 |
| Conventional Commits | Yes | `feat(stories): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| Scope label matches filter | Yes | The card names the state it counts, in the map's own words |
| Docs | Yes | `guides/data-stories.md` (desktop hover); the design page marks #1691 built and lists #1737 and #1738 |
| Tests | Yes | Unit tests for the sentence and the card; a browser check that fails on main and passes here in three engines, run by hand |
| Python, dbt, naming, keys, years, match evidence, telemetry | n/a | Frontend and docs only |

**Issue #1691 "Done when":** the hover card and the keyboard-focus card show the state's counts above the quote, in
the same words and numbers as the line under the map (met); a state with meetings and no quote still gets a card
(met in code and unit test; no such state in today's data to check in a browser); the numbers come from data the map
holds and nothing is fetched on hover (met, checked); the card never covers the map and `map-taps.check.mjs` is no
worse than on main (met; that check's eight failures are older, #1722).

## Test Coverage

Unit: the sentence with sides, with a missing stance, with a reading, with both, with no meetings; the card's line for
a state with and without counted meetings; the card with counts and a quote, and with counts alone. Browser, by hand,
three engines: three hovered states and three reached by keyboard on each of two pages, the order of counts and quote,
no request to our API on hover, the card off the map, a card for every state with meetings. Not covered: a state with
meetings and no quote in a browser (none in the data); windows shorter than 900px (#1738); the topic stories' maps in
a browser.

## Verdict

approve-with-nits. Both Important findings are fixed on the branch. Merge when the required checks are green on the
head commit.
