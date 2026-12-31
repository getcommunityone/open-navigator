---
title: Deadly crashes layer
description: The Traffic safety map's locations layer, every deadly road crash with a location from the federal record, and what we leave out to protect people.
sidebar_label: Deadly crashes layer
---

# Deadly crashes layer

Owner issue: [#4022](https://github.com/getcommunityone/open-navigator/issues/4022). Owner, 2026-12-15, on the Traffic
safety map for Georgia: "we should show location of deadly accidents here."

The Traffic safety map has a **Deadly crashes** button beside Comments (`?layer=crashes`), on the national map and in
every state. It is a locations layer like health centers (#2960): dots show only when the reader picks it, and the
choice carries from the national map into a state.

The crashes are drawn on the same state and county shapes as the data center sites, with counted marks; clicking one
opens the street map there. The drawing is shared by every locations layer:
[One shape map for every locations layer](entertainment-locations-layer.md#one-shape-map-for-every-locations-layer).

## Source

NHTSA's [Fatality Analysis Reporting System](https://www.nhtsa.gov/research-data/fatality-analysis-reporting-system-fars)
(FARS): every crash on a public road in the 50 states and DC in which someone died within 30 days. Public U.S.
government data, one file a year. How it is loaded: [Deadly crashes data](fatal-crash-layer.md). Loaded on 2026-12-16:

| Year | Crashes in the file | Status |
| --- | --- | --- |
| 2020 | 35,935 | final |
| 2021 | 39,785 | final |
| 2022 | 39,422 | final |
| 2023 | 37,769 | final |
| 2024 | 36,297 | annual report file: can still change |

## What is never shown

These are real deaths, and families may see the map (`AGENTS.md`, "Privacy and data ethics").

- The loader opens only `accident.csv`, the crash-level file. The person, vehicle and toxicology files in the same zip
  (age, sex, race, each person's alcohol and drug results, injuries) are never opened.
- Bronze keeps every column of `accident.csv`, including the day, the hour, the hospital times and, for 2020, the count
  of drinking drivers (`DRUNK_DR`). None of those is served: with the place, they could point to one person.
- A crash is never joined to a news story or an obituary.
- One crash serves only: the road, the city, the county, the month and year, how many people died, and whether someone
  outside a moving vehicle was involved. A test fixes that list (`tests/test_api_deadly_crash_points.py`).

## What is left out of the map

- A crash with no coordinates in the source.
- A crash whose point falls in another state than the one that reported it (a wrong point).
- Crashes where no one died: they aren't in FARS.

The info button next to the title says so. The title counts only what is on the map ("mapped in Georgia").

No rising or falling claim is made from these counts. One would need a rate, such as deaths per mile driven.

## The table: `fatal_crash`

`dbt_project/models/marts/fatal_crash.sql`, published to `public` by `publish_public_serving`.

- **Grain:** one row per crash with a location.
- **Keys:** PK `fatal_crash_id` (`<crash year>-<NHTSA case number>`). FK `county_jurisdiction_id` → `jurisdictions`, the
  county whose Census boundary contains the point. A point in no county (a bridge, the shoreline) keeps the county the
  source names.
- **`is_final`** is false for the newest year (2024), because NHTSA can still change its annual report file. The
  loader sets it: years after `--final-through` (default 2023) are not final.

## Serving

- `GET /api/traffic-safety/crash-clusters?bbox=&zoom=&state=`: crashes in view, grouped in the database by map area and
  zoom. A group's number is crashes. From zoom 14 each crash stands alone.
- `GET /api/traffic-safety/crash-states`: crashes and deaths per state, with bounds and the years covered.
- `GET /api/traffic-safety/streets?state=&city=`: one town's crashes, counted by where they happened
  ([#5869](https://github.com/getcommunityone/open-navigator/issues/5869)), grouped by the road the source names, for the traffic
  safety [topic site](topic-sites.md) (#5260). Each crash has only its year, month, deaths and whether someone outside a
  moving vehicle was involved. Crashes with no road name are counted in `unnamed_crashes`. Both the town asked and the source's city are compared the
  same way: the whole words Saint, Fort and Mount read as St, Ft and Mt, then letters and digits only, so "Saint Louis"
  and "St. Louis" find both spellings.
  The town's own boundary decides, as in My block, so both give one number (60 for Tuscaloosa, where the city written in the
  record gives 48: it is missing from 14 and names the next town on 2). Only a name that is no one city or town of ours is
  matched against the city the record writes.

## Refresh

NHTSA publishes once a year, usually in spring.

1. `python -m ingestion.fars.load --years 2021-2025 --final-through 2024` (the five newest years; NHTSA also reissues
   the year before as final). Nothing is removed from bronze: staging reads each year's newest load.
2. `dbt build --select stg_fars__accident fatal_crash`, then `dbt run-operation publish_public_serving`.

A year dropped from `--years` stays in bronze and on the map. To keep the map at five years, limit the years in
`stg_fars__accident`.
