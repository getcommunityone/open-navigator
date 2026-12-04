---
pr: 1712
branch: fix/1706-county-hover-card-in-view
title: "fix(stories): the county hover card is drawn in view, and a click keeps it open"
author: jcbowyer
reviewed_at: 2026-12-03
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: fix(stories): the county hover card is drawn in view, and a click keeps it open

## Summary

The PR fixes a P0 from the hands-on review (#1689): on a state's map in the data center story the county card was
drawn under the map's key, below the fold of a 766px-tall window. It is now an overlay inside the map, in the corner
away from the county; a hovered card lets the pointer through, and a click pins it. The first review found three
Important faults (a card that could never be clicked on pages that drill, a pin that survived a change of state, and
pins on pages that have a card slot). All three are fixed on the branch and re-checked in a browser. Test coverage of
the interactive behaviour is thin and the PR says so.

## Scope of Change

- Files changed: 6 (+114 / -11 before the review fixes), plus this review file
- Areas touched: web_app, web_docs
- Commits:
  - 8545fa2b fix(stories): the county hover card is drawn in view, and a click keeps it open
  - a follow-up commit with the review fixes below
- Range reviewed: merge base with `main`..8545fa2b

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | re-runs on the head commit |
| Documentation Build (Docusaurus) | re-runs on the head commit |
| Backend Tests (Python) | re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | re-runs on the head commit |
| PR conventions (linked issue) | pass |

Local, on the head commit: `npx vitest run` 138 files and 1,169 tests pass; `npx tsc --noEmit` clean; `npx eslint` on
the changed files clean. The `e2e/` checks were not run (they need the local API).

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. Placement and interaction only; no number or text is added to the card.
- Personal data, privacy and data ethics: clean. The card shows what it showed before.
- Destructive or bulky data changes: clean.

## Strengths

- The overlay is out of the flow, so nothing in the column shifts, and the corner choice is a small pure function.
- Pages that give the card a text-column slot are untouched, and phones still get no card (`!touch` guards both pin
  sites; the phone expectations in `e2e/map-taps.check.mjs` still hold by reading).
- `stance.css` changes a comment only.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **`StoryCountyMap.tsx`, the overlay condition. Fixed on the branch.** `overlay` was `chrome && !cardSlot`, which is
   also true on the topic stories (`TopicStory.tsx:483`, `TopicCountyMap` with `onDrill`). Pinning only happens without
   `onDrill`, so there the card would have had `pointer-events: none` for good and its "Open the story" button and
   recording could not be clicked. Verified by reading the props against the condition and the CSS. Fix made: the
   overlay applies only when the page doesn't drill (`!onDrill`); pages that drill keep the card where it was. The
   topic stories' placement is #1715.
2. **`StoryCountyMap.tsx`, a pin that outlives its state. Fixed on the branch.** Nothing cleared `pinned` when
   `stateCode` or the data changed, so after a change of state the stale id dimmed every county until Escape. Fix
   made: a pin is cleared when `stateCode` changes and when the pinned county is not in the new data.
3. **`StoryCountyMap.tsx`, pins on pages with a card slot. Fixed on the branch.** A page with a slot and no drill
   would have kept its card open where it used to hide after 400ms. Fix made: only the overlay card can be pinned.

### 🔵 Nits / suggestions (Minor)

1. **Escape handling. Fixed on the branch.** The capture handler stopped the key, so the map's own key handler never
   ran and its live-region text was not cleared. Now the capture handler only unpins and the map's handler hides the
   card and clears the text. Checked in a browser: the card closes, the dimming clears, the story stays open.
2. **Escape with focus inside the card. Fixed on the branch.** `StoryClose` stands aside only when focus is inside an
   active map. The overlay card's wrapper now carries the same markers, so Escape from a link in the card is the
   map's. Not exercised in the browser: the card checked had no link to focus.
3. **Announcement.** A hovered card is announced only through the map's existing live text; the quote itself has no
   live region. Not a regression.
4. **Tests.** `countyCardCorner.test.tsx` covers the corner function and the wrapper's attributes. The pin, Escape,
   touch and overlay conditions, the pointer-events CSS and the stale-pin cases have no automated test; they were
   checked by hand.
5. **`e2e/map-taps.check.mjs`** asserts "beside the map, not over it" for the home and national maps only. The county
   overlay is by design over the map; no check covers it.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1706-county-hover-card-in-view`; `Closes #1706`; the issue has the four parts and a dated note narrowing it; follow-ups #1707, #1691, #1715 |
| Conventional Commits | Yes | `fix(stories): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| Docs | Yes | The county-card paragraph in `guides/data-stories.md` |
| Tests | Partly | The corner choice has tests; the interaction is covered by a browser check, not a test (nit 4) |
| Python, dbt, naming, keys, years, scope label, match evidence, telemetry | n/a | Frontend and docs only |

**Issue #1706 "Done when":**

- Met by a hand check at 1694 x 766: the card is in view on hover; it never sits under the pointer; a click keeps it
  open until another county or Escape.
- Not checked: 1440 x 900, and keyboard focus with a screen reader.
- Not met, and stated: "a check at a short window fails when the card's box leaves the window" (no automated check);
  the topic stories (moved to #1715 by a dated note).

## Test Coverage

Unit tests: the corner choice and the wrapper's attributes. Browser checks at 1694 x 766 on Virginia: hover (in view,
pass-through), pin (takes clicks), Escape (card closes, story stays), all re-run after the review fixes. Nothing
automated covers the placement or the pin.

## Verdict

approve-with-nits. The three Important findings are fixed on the branch. Merge when the required checks are green on
the head commit.
