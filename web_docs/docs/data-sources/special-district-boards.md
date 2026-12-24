---
title: "Special district boards"
description: "The board of each special district we track, and where its usual name comes from: the Census Bureau's 2022 descriptions of local government in each state."
tags: [governing-bodies, special-districts, census, seed]
---

# Special district boards

Fire, water, library, housing and other special districts are each run by a board.
`special_district_governing_body` has one row for each district we track
([which ones](../development/special-districts-tracking.md)), 10,361 in all
([#2877](https://github.com/getcommunityone/open-navigator/issues/2877)).

## Where the name comes from

No name here is confirmed for the district itself, so `name_source` is always `default`: never show one as the board's own
name without saying so. `name_basis` says which kind of default it is.

| `name_basis` | Meaning |
|---|---|
| `census_2022` | The usual name for that kind of district in that state, from the Census Bureau's [Individual State Descriptions: 2022](https://www.census.gov/content/dam/Census/library/publications/2024/econ/2022ISD.pdf) (April 2024, public domain) |
| `generic` | "Governing Board", because the report names several kinds of board, or none, or doesn't cover the kind of district |

## The seed

`dbt_project/seeds/special_district_board_names.csv` has one row per state, Census function and words in the district's
name. For example, a Colorado fire district has a Board of Directors and an Idaho one a Board of Commissioners.
`report_heading` says which kind of district in the report the name describes.

The rows were read by hand from the report. Where a state's section gives more than one kind of board for the same kind of
district, there is no row: Illinois park districts have trustees or commissioners, and Kansas library districts have
directors or trustees. For some housing authorities the report says only that commissioners are appointed; the seed calls
them a Board of Commissioners.

To correct a name, edit the seed and rebuild `special_district_board_names` and `special_district_governing_body`.

## What is not here yet

- **The people on the board.** We hold no source that lists them.
- **Meetings.** Matching district meetings is [#2875](https://github.com/getcommunityone/open-navigator/issues/2875).
- **The main table of bodies.** `governing_body` points to `jurisdictions`, which has no special districts until
  [#2880](https://github.com/getcommunityone/open-navigator/issues/2880). The columns and ids match, so the rows can move
  there then.

## Checks

- `assert_tracked_district_has_one_board_2877`: every tracked district has one board, and no other district has one.
- `tests/test_special_district_board_names_2877.py`: the seed is well formed and gives the names the report gives.
