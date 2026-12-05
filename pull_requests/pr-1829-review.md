---
pr: 1829
branch: fix/1770-bars-not-squares
title: "fix(stories): a split count is drawn as sorted bars with count and share, not a grid of 100 squares"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: coordinator (Claude Opus 5.5)
verdict: approve-with-nits
---

# PR Review: fix(stories): a split count is drawn as sorted bars with count and share, not a grid of 100 squares

## Summary

Closes #1770. The owner found the 100-square grid very hard to read. A split count is now drawn as sorted bars, each with its name, count and share. Stances keep their colours.

`BoxWaffleChart` and `waffleGrid` are removed.

## Checks

- `npx tsc --noEmit` clean.
- `npx vitest run`: 163 files and 1,437 tests pass.
- eslint clean on the changed files.
- In Chromium on the desktop, Alabama's concerns screen reads "Traffic 76 · 44%" down to "Electricity costs 1 · 1%".
- `e2e/story-fit.check.mjs` on Alabama, at 360 x 740 and 412 x 915: all screens fit.

The phone check caught two faults in earlier versions, both fixed:

- The box strip, added to every bars screen, pushed Sites and Meetings past the bar.
- Seven full-size bars pushed Concerns past the bar.

## Scans

All four clean. Shares are computed from the served counts. "Under 1%" is used, never "0%".

## Findings

### Blocking / Important

None.

### Nits

1. A screen with large bars (20 or more records) has no box strip. Before, the grid was the target of the screen-to-screen flight there. Left: the flight then lands nowhere on those screens.
2. Not checked in Firefox or WebKit. Only Alabama's story was phone-checked.

## Verdict

approve-with-nits.
