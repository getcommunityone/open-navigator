---
title: State and U.S. House districts
description: How a town's Government tab names a reader's state senate, state house and U.S. House district, and who holds each state seat, for any point in any state.
---

# State and U.S. House districts

Council districts come city by city, from each city's own map ([Council districts](council-districts.md), #4218), so
most towns have none yet. State senate, state house and congressional districts are published for the whole country by
the U.S. Census Bureau, so every reader can find theirs. Issue: #4404. Owner's ask, 2026-12-17: every resident should be
able to find their district.

## What the reader sees

On a town's Government tab (`/jurisdiction/:jurisdictionId/government`):

- **Where we hold the city's council map:** after the reader taps a spot or uses their location, the council answer is
  followed by a button, **Find my state and U.S. House districts here**.
- **Where we don't:** under the line saying so, a button, **Find my state and U.S. House districts**, which asks for the
  device's location.

The answer is one line per chamber: "State senate: State Senate District 21. Held by Gerald Allen." A district elects
several members in some states (New Hampshire, Idaho, Arizona), so every member is named. Where we don't hold who holds
the seat, the line says "We don't have who holds this seat yet": we never guess. Congress members aren't held yet, so
the U.S. House line names the district only.

## The point is used once and never kept

The council district is found on the reader's device. The state and congressional districts need the Census Bureau's
lookup, so the point leaves the device only when the reader presses the button, and the page says so beside it. The
point goes in the body of `POST /api/governing-body/districts`, the same way as `POST /api/governing-body` (#244, #4312):
never in a link, a log, a trace or a cache, and an address is refused (#4340). The route shares that route's rate limit.

## Where the answer comes from

| Part | Source | Vintage |
|------|--------|---------|
| Which district holds the point | U.S. Census Geocoder, `geographies/coordinates`, `Public_AR_Current` / `Current_Current` (all layers) | the Census's current districts (in December 2026: 2026 state legislative districts, 120th Congress) |
| District names and the list of every district | Census cartographic boundary files `cb_2025_us_sldu_500k`, `cb_2025_us_sldl_500k`, `cb_2025_us_cd119_500k` (public domain) | 2025 |
| Who holds each state seat | Open States, through `body_membership` (current seats of each state's senate and house) | refreshed with the Open States load |

The Census Geocoder names its layers with the year ("2026 State Legislative Districts - Upper", "120th Congressional
Districts"), so the API finds each layer by the words that don't change. Its GEOIDs are our `geoid`. When the Census's
current districts are newer than our boundary file and a GEOID isn't in our table, the answer keeps the Census's own
label and names no member.

## Data

- **Bronze:** `bronze.bronze_census_boundary` rows with `layer` in (`sldu`, `sldl`, `cd`), loaded by
  `python -m ingestion.census.boundaries --layer sldu --layer sldl --layer cd` after
  `python packages/scrapers/src/scrapers/census/download_census_shapefiles.py --year 2025 --types sldu sldl cd --extract`
  (about 36 MB in all). 1,961 state senate, 4,875 state house and 441 congressional districts in 2025.
- **`legislative_district`** (served): one row per layer and district. `legislative_district_id` (`'<layer>:<geoid>'`,
  PK), `layer`, `geoid`, `state_code`, `state`, `district_name`, `district_label`, `vintage`. The polygons stay in bronze,
  as for `census_block_group`: the API finds districts through the Census Geocoder, and serving holds no PostGIS
  geometry.
- **`legislative_district_member`** (served): one row per district and current legislator. PK
  (`legislative_district_id`, `legislator_person_uid`); FKs to `legislative_district` and `legislator`. A seat is matched
  to its district by name, compared without case, punctuation, the words "and", "district" and "ward", or leading zeros
  (Open States "Merrimack 8" is Census "Merrimack 08"). Idaho's seats ("10A", "10B") fall back to the district number.
  On 2026-12-18, 7,302 of 7,387 current seats matched. Left out: New Hampshire's floterial districts, which the Census
  file doesn't draw, and at-large seats. Nebraska and DC show no members because Open States' seats for them aren't in
  `body_membership`.

## Change from the issue's contract (2026-12-18)

The issue planned a `geom` column on `legislative_district` and a point test in our own database. Served tables hold no
PostGIS geometry (none does today, and the API never runs a spatial query), so the polygons stay in bronze and the
Census Geocoder, which `POST /api/governing-body` already uses, finds the district. Members are in their own table,
since a district can have several.
