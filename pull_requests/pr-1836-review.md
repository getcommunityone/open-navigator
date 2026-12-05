---
pr: 1836
branch: fix/1835-state-map-simpler
title: "fix(stories): a state's map has four colours, six labels and its notes in a panel"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: coordinator (Claude Opus 5.5)
verdict: approve-with-nits
---

# PR Review: fix(stories): a state's map has four colours, six labels and its notes in a panel

## Summary

Closes #1835. A state's county map is simpler in three ways:

- four colour categories, down from up to eight key entries;
- at most six town labels, at 13px or more;
- the notes moved into "How to read this map · data table".

## Checks

- `npx tsc --noEmit` clean.
- `npx vitest run src/components`: 287 tests pass.
- Checked in Chromium on Alabama's map; screenshot looked at by hand.

## Scans

All four clean. No figure changes; only colours, labels and layout.

## Findings

### Blocking / Important

None.

### Nits

1. **Meaning folded in.** A county coloured Against may rest on counted speakers, sorted comments or a reading of a meeting. The panel says how each is made. This reverses the separate tints of #1674 and #1117, at the owner's request.
2. **Not checked on a phone.** The phone fit was not run.

## Verdict

approve-with-nits.
