---
pr: 5553
branch: fix/5552-new-pages-small-faults
title: "fix(web_app): four things on the new pages say something that isn't so, or can't be read"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 8d71f5e55c01b5f0c1fe3ca5f8b63d63de06db51
verdict: approve-with-nits
---

# PR Review: fix(web_app): four things on the new pages say something that isn't so, or can't be read

## Summary

Four small corrections found by scoring the new pages: a town's votes card with nothing counted, the picture credit under Home's
tiles, the weekly page's sentence for a week with no meetings, and a chart label drawn over its line on a phone.

## Scope of Change

Five files in `web_app/src`, their tests and one docs page. No API, data or route change.

## CI Status

Read from the PR's checks on the latest commit before merging.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- On a phone the chart's last label now sits close to the point for 2023, the highest one under it. It is clear of the line, but a
  reader could take it for that year's. The figure and its year are also written out over the chart.
- The quiet week's section repeats what the counts line at the top of the page says. It keeps the link to the last week with
  meetings, so it stays.
- `place/DiscussionBreakdown.tsx` isn't drawn in `ChartFrame`, as the chart rule asks. It wasn't before this change either.

## Neutrality, privacy and content safety

- No made-up figure: the card now shows an empty state where it showed 0 to 0.
- Real photos and drawn pictures are told apart in the credit.

## Verification

- 67 tests pass: the four files with new cases and the seven guard tests.
- Seen on the local site: the votes card and Home's tiles at 390 px, the chart at 390 and 1440 px. The quiet week was checked by
  its test only.

## Verdict

approve-with-nits
