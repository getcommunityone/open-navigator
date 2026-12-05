---
pr: 1872
branch: fix/1870-chips-stories-only
title: "fix(header): the topic chips open stories only, and education leaves the row"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: coordinator (Claude Opus 5.5)
verdict: approve-with-nits
---

# PR Review

Closes #1870. Every chip in the header now opens a story, and education is out of the row.

## Checks

- Tests: 309 pass. The test for the row rule was written first.
- `npx tsc --noEmit`: clean.

## Scans

All four clean.

## Findings

Nit: while the topic catalog loads, the row falls back to the short built-in list of stories for a moment.

## Verdict

approve-with-nits.
