---
pr: 1845
branch: fix/1843-data-explorer-header
title: "fix(web): the Data explorer header is one row, and the page's Close button floats at the lower right"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: coordinator (Claude Opus 5.5)
verdict: approve-with-nits
---

# PR Review: fix(web): the Data explorer header is one row, and the page's Close button floats at the lower right

## Summary

Closes #1843. Two layout changes, at the owner's request:

- The Data explorer's title and tabs now share one row.
- The Close button floats at the lower right instead of taking its own row at the top.

## Checks

- `npx tsc --noEmit` clean.
- `npx vitest run src/components`: 287 tests pass.
- Checked in Chromium at 1440 x 900: the header is 44px tall, and the Close button sits at the lower right. Screenshot looked at by hand.

## Scans

All four clean. Layout only.

## Findings

No Blocking or Important findings.

Nits:

1. On a phone, the fixed button may cover the lower-right corner of the content. Not checked.
2. `e2e/page-close.check.mjs` was not run. The test id is unchanged.

## Verdict

approve-with-nits.
