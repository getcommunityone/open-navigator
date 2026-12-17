---
pr: 4264
branch: feat/2927-zip-block-population
title: "feat(lookup): open the right town from a ZIP, with a question only when the ZIP is split"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: claude (agent, same session that wrote the change)
head_sha: e91e2ddaa69090b6f839d0b8bdec9f18a99f8aa1
verdict: approve-with-nits
---

# PR Review: open the right town from a ZIP

## Summary

Adds `zip_jurisdiction_overlap`, the share of each ZIP's 2020 population inside each place, county and school district,
built from Census blocks. The ZIP lookup opens the right page without asking when one place holds the ZIP, and asks one
question when it doesn't. Towns are then opened by record id instead of by name.

## What was checked

- **Data:** dbt build 24 of 24. 203,374 rows for 33,631 ZIPs. Block population sums to 331,449,281 for the 50 states and
  DC, the published 2020 count, and 3,285,874 for Puerto Rico. Place rows sum to the ZIP totals with no mismatches.
- **Keys:** primary key (zcta, layer, jurisdiction_id) and a foreign key to `jurisdictions`; data contract regenerated.
- **Privacy:** the ZIP is masked in access logs, request logs and spans, with tests. Nothing about the reader is stored on
  the server. The browser keeps only the place's record id, beside the place it already kept.
- **Names:** "Nashville" used to return 404, and "Lexington, MA" opened a Census village with no government. One shared rule
  (`NAMED_PLACE_WHERE`, `NAMED_PLACE_ORDER`) now serves the place lookup and saved places.
- **Tests:** 343 + 66 Python, 3,416 web, type check clean. After merging main (#4262 edits the same publish lists), the 74
  publish, privacy and favorites tests pass.
- **Browser** (production build, phone width): 35405 asks one question, 37203 opens Nashville, "Lexington, MA" opens the
  town. The ZIPs made no outside geocoder call.

## Findings

### Blocking

None.

### Nits

- `population_share` uses 2020 residents. ZIPs and cities created since then aren't in it; a ZIP it doesn't hold falls back to the geocoder.
- Nashville's page title still shows the long "Nashville (Metro Nashville and Davidson County)". That is the place's
  display name and is unchanged here.

## Before production

The table isn't in the production database. Until the owner publishes it, the ZIP lookup there finds no rows for the ZIP
and the site falls back to what it does today.
