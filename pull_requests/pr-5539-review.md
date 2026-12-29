---
pr: 5539
branch: feat/5538-maps-page
title: "feat(maps): the Maps page in the new design, with the places listed in order"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 345fb2264
verdict: approve-with-nits
---

# PR Review: the Maps page in the new design (#5538)

## Summary

Maps is rebuilt on the Claude prototype: labelled pickers at every width, the places listed in order beside the map, and one
title, key and bar. An independent reviewer read it twice. The first reading found eleven faults, the second found four
more and one half-done fix. All are fixed. The most serious were older faults that the list made visible: a town map
marked "2024" mixed figures from 2022 and 2012, and ZIP code dollars were printed as percents.

## What the independent review found, and what changed

| Found | Now |
|---|---|
| ZIP code dollars showed as percents when compared with the U.S. | ZIP codes go through the same three kinds of number as every other place |
| Town maps mixed years: each town showed its own newest figure under the year picked | Every place shows one year we hold, and the title, list and card name it |
| A town's rank was statewide, while the list showed one county | Both are ranked inside the county |
| The card took inflation off by default, the list didn't | Both show the figure as published. "Real" is a choice |
| A ZIP code picked in the list didn't change the card | It does, and it is left behind with the ZIP code view |
| A link into a county opened with no card, and one into a state's towns with no list or key | All three are there |
| Connecticut's planning regions and two Alaska areas have figures and no outline | They are listed, and the bar explains Connecticut. The second reading found that note in other states while outlines loaded; it is for Connecticut only |
| Puerto Rico was in the State picker, and the map doesn't draw it | It is offered only when already open |
| Two counties with one name ("Richmond") couldn't be told apart | Full names in the picker, list, card and on the map |
| The key for meeting topics used another range than the map | One range |
| Small **Clear pin** button, no focus ring on the map card | 44 px, and a visible ring |
| Inflation came off a town's figure with the year picked, not the year it is from | One function gives the year for the strip, the card and its changes |

## 🔴 Blocking

None. The automatic review's "possible hard-coded financial figure" is the expected values in `rankedPlaces.test.ts`. No
figure is written into the page.

## 🟡 Should fix

None in this change. Two gaps in the data have issues: town figures stop at 2022 for most states (#5541), and the price index
has no years from 2016 (#5540). The page says so where it matters.

## Found by a second reading of the seven changes together, and fixed

- 🟡 "Compared with the U.S." compared each place with an average of the states weighted by population, not with the
  published U.S. figure. For 2022 home values the two are $324,967 and $281,900, so Florida showed as below the U.S. when it is above.
  The sum was on the page before; the name was new. It now says "Compared with the average of the states" everywhere.
- 🟡 The same choice on a count (population) said California was far "above the U.S.". It is off for counts, with the reason
  next to it, and an old link that asks for it shows the figure itself and says so.
- 🔵 The bar said "we don't have city and town outlines for this state yet" while they loaded, and after a failed request.
  It now says loading, could not be loaded, or we don't have them. Checked with a normal, a slow and a failed request.

## 🟢 Nits

- The browser's Back button leaves the page rather than going back up a level, as before.
- The round ⓘ buttons are 18 px on a phone.
- `CensusDrilldownMapPage.tsx` still has `@ts-nocheck`, and an unused `enterLocalAtCountyCentroid`. Its source tests
  stand in for the type check on the parts changed here.
- Analysis keeps two axe findings it had before (`nested-interactive`, `target-size`).
- With an older year picked, the card can still say "peaked in 2024".

## Checks run

- Related vitest files and the seven guard tests: 0 failed. Scoped `tsc`: no errors. eslint: only the errors these files had before.
- Local browser: a walk through every control, then each case the two readings named (Maryland towns and ZIP codes in 2024,
  2015 and 2012, Connecticut, Alaska, Puerto Rico, Virginia, Missouri, Minnesota, Alabama with no county). No page errors.
- 320, 390, 768, 1200 and 1440 px, six views each: no sideways scroll, one main heading, one key per map. axe finds nothing on the map views.

## Rules

- **No fabricated data:** every figure comes from the Census files or the API. A place with none says "No figure".
- **Charts:** the map and the list are in `ChartFrame`. The title says what the figures show, and falls back to a plain description.
- **Our numbers match:** one sum gives the rank, the list and the title, with a test.
- **Trends:** "Change from last year" is off where there is no year before.
- **Neutrality and privacy:** Census measures for places. No person is shown, and nothing new is stored or sent.
- **Docs:** the navigation guide, the site map and the header decision page are updated.
