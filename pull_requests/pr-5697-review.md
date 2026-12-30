---
pr: 5697
issue: 5636
branch: feat/5636-block-streets-label
title: "feat(privacy): name a home's block by its streets, or its tract by its part of town"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: 7f7c429a56c7c8dd600f407798c7a50b15025cef
verdict: approve-with-nits
---

# PR Review: name a home's block by its streets, or its tract by its part of town

## Summary

A private home is said by its Census block, named by the streets around it, when 10 or more homes are in that block. Any other
home is said by its part of town and main roads. The names come from public 2020 Census files. The address is still never served.

## Scope of Change

- Ingestion: `home_tracts` keeps the 2020 block; new `block_streets` loads outlines, streets and main roads per county.
- dbt: new `int_census__home_area`; `event_place_home`, `event_decision_home` and the public views use its names and points.
- Web app: the text pattern that holds back quotes about a home knows the new names. API: descriptions only, no field changes.

## CI Status

Running when this was written. The PR is merged only when the required checks are green.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None open. Found and fixed while reviewing:

- The web app found a home by the words "Census tract", and used that to hold back residents' quotes. The new names would have got past it. All 50,067 names built so far were run through the new pattern; one form was missed and is now covered.
- A build from another branch, run before `event_place_home` was rebuilt, would have failed on a missing column. The public view no longer needs that column.

### 🔵 Nit (Minor)

- About one home in five in a block with 10 or more homes is still shown by its tract, because creeks, rail lines or unnamed roads are more than half of the block's outline.
- The privacy filter would shorten some street names ("Shannon Heights Blvd") if it ran after the area is put in. It never does: the words go in last.
- For 12 of 4,000 sampled names, all with numbered county roads, the policy question rows leave the area out. That is the safe side.
- "Paving in north Springfield" is also taken for a text about a home, so a quote may be held back without need.
- The tract's number is served (`tract_geoid`) but not shown behind an info button yet.

## Neutrality and privacy

- The codes of the block and block group, the address and the home's own point are in no public view (test on every view, both publish modes).
- 9 homes, or no count, means the tract. Two blocks in one decision means the tract. A test covers each.
- A person's name still never stands beside the area.
- Nothing stored is removed or blanked. Existing rows of `bronze.place_home_tract` only gain the block.

## Verification

- Python: 33 new tests; 153 of the older home, reading and nightly tests (3 failed on the new column and list, fixed); 249 word, page and lookup tests.
- Web: 106 tests in 5 files, then 85 in the 2 changed again. `npx tsc --noEmit` is clean.
- dbt, local: `build` of the three models, 32 passed, no warnings.
- In a browser, at 1280 and 390 pixels: the decision from the owner's picture names its block, with no page error. The decisions map opens with no page error.
