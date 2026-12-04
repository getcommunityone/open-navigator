---
pr: 1783
branch: fix/1768-map-card-beside-map
title: "fix(stories): a map's hover card is drawn beside the map, at the lower left, never over it"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: read-only subagent (Sonnet) and coordinator (Claude Opus 5.5)
verdict: approve-with-nits
---

# PR Review: fix(stories): a map's hover card is drawn beside the map, at the lower left, never over it

## Summary

The PR closes #1768 and #1738. The owner: "if you mouse over a location the youtube video appears in the wrong place" and "Don't make the video overlap the map". The map's quote card and video were drawn inside the state map's box, over the map (#1712), and under the national map where the window cut them off. Each story screen now has one place for the card in its text column, at the lower left, and the three maps draw their card there.

The reviewer found nothing blocking and five things to fix. All five are fixed on the branch:

1. The reduced-motion rules never applied: that layout is `snap` with `data-fade`, not `stacked`.
2. The card had no height limit, and a card kept open by a click covered the text with no way to close it by mouse.
3. The slot came before the map in the document, so Tab never reached the card.
4. Escape inside a kept card did nothing.
5. Two passages of the guide still described the old places.

## Scope of Change

- Files changed: 13 (+318 / -92) when reviewed, 15 (+539 / -98) with the review fixes, plus this review file
- Areas touched: web_app, web_docs

## CI Status

| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | re-run on the head commit |

Local, on the head commit's code: `npx tsc --noEmit` clean; `npx vitest run src/components/stance src/hooks` 37 files, 196 tests pass. `e2e/map-card-place.check.mjs`, Chromium, a dev server reading the live API:

- `main` failed 16 of 32 items (the earlier version of the check).
- This branch: 76 checked, 0 failed. Since the review fixes the check covers:
  - the card is visible at its centre and corner, and below the story's top bar;
  - Close and Escape each remove a kept card;
  - Tab from the map lands in the card;
  - the reduced-motion layout.

## Scans (secrets, fabricated data, personal data, destructive data changes)

All four clean. The card shows the same served passage and counts as before.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important): all five fixed on the branch

1. **Reduced-motion rules were dead code.** The slot is now placed for the layouts that really occur at 768px and up: pinned, and snap with `data-fade`, where it sticks to the bottom of the screen's scroller.
2. **No height limit, and no way to close a kept card by mouse.** The card has a height limit and scrolls inside itself. A kept card has a Close button that returns focus to the map.
3. **Tab never reached the card.** The slot is now the grid's last child, after the map, placed by CSS only. Tab from the map reaches the card, and a card shown by keyboard is not hidden on the way.
4. **Escape inside a kept card did nothing.** It now closes the card and returns focus to the map. It does not close the story.
5. **Stale docs.** The desktop hover bullet now says where the card is drawn, and that a kept card has a Close button.

### 🔵 Nits / suggestions (Minor)

1. A desktop window narrower than 768px has no slot, so the card is drawn in the flow under the map. Left.
2. `MapCardSlot.test.tsx` mostly restates the hook. It now also holds the slot as the grid's last child. Left.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Closes #1768 and #1738 |
| Conventional Commits | Yes | With the co-author trailer |
| No fabricated data | Yes | Scan clean |
| Docs | Yes | `guides/data-stories.md`, corrected in review |
| Tests | Partly | Browser check by hand; the unit tests were written after the code |

## Verdict

approve-with-nits. Merge when the required checks are green on the head commit.
