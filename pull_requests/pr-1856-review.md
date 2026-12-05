---
pr: 1856
branch: fix/1835-map-labels-key
title: "fix(stories): every circle on a state's map has its town's name, and the empty colour says what it means"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: coordinator (Claude Opus 5.5)
verdict: approve-with-nits
---

# PR Review: fix(stories): every circle on a state's map has its town's name, and the empty colour says what it means

## Summary

Refs #1835. Two changes, at the owner's request:

- Every circle on the map is labelled where there is room.
- The empty colour's key entry is in plain words.

## Checks

- `npx tsc --noEmit` clean.
- `npx vitest run src/components`: 293 tests pass.
- Checked on Alabama's map: all 19 circles are labelled.

## Scans

All four clean. Labels and words only.

## Findings

No blocking or important findings.

Nits:

1. A state with many towns close together may still leave a circle unlabelled where no placement has room.
2. Not checked on a phone.

## Verdict

approve-with-nits.
