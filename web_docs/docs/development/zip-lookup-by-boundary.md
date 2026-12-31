---
title: ZIP lookup by boundary overlap
description: How a ZIP resolves to its city or unincorporated county, county, school district and special districts from Census population overlap, and when the reader is asked a question.
---

# ZIP lookup by boundary overlap

Issue: [#2927](https://github.com/getcommunityone/open-navigator/issues/2927) (epic #2870).

Before this, `AddressLookup` took the city from geocoder results (`resolveZipToChoices` in
`web_app/src/utils/resolvePlace.ts`), which can't tell a ZIP wholly inside one city from one that is partly
unincorporated. Since 17 December 2026 the table behind the lookup is built: 33,631 ZIPs with residents.

## The rule (owner, 2026-12-09)

The reader takes an action only when the ZIP has more than one answer. For each layer (`place`, `county`,
`school_district`):

- one jurisdiction holds at least **95%** of the ZIP's population → it is resolved, with no question;
- otherwise the reader gets **one question for that layer only**, one choice per jurisdiction, each with its real
  population share (for example "Is your home inside Tuscaloosa city limits?").

The unincorporated part of a ZIP has `layer='place'` and the county's `jurisdiction_id`. A layer with no overlap rows is
neither resolved nor asked; nothing is filled in.

Special districts are never a question: a home is in several at once. They come as a list (see below).

Decision (cloud worker 2, 2026-12-15): a choice under **1%** of the ZIP's population is left out of a question, so a
sliver of a neighbouring town doesn't clutter it, unless that would leave fewer than two choices.

## Built so far

- `api/zip_lookup.py`: `resolve_zip(zip, rows)` turns overlap rows into the `GET /api/lookup/zip/{zip}` body
  `{zip, resolved: [{layer, jurisdiction_id, name}], questions: [{layer, choices: [{jurisdiction_id, name,
  population_share}]}]}`. `normalize_zip` accepts `35401` or `35401-1234` and refuses anything else.
- Tests: `tests/test_zip_lookup.py` (a whole ZIP, a ZIP partly inside city limits, a multi-city ZIP, the 95% edge,
  slivers, special districts, no rows).

- `api/routes/zip_lookup.py` (2026-12-16): `GET /api/lookup/zip/{zip}` reads `zip_jurisdiction_overlap` joined to
  `jurisdictions` for the name and returns `resolve_zip`'s body plus `available`.
  - Until the mart is published on the database, the answer is `available: false` with empty `resolved` and
    `questions`, so the site keeps its geocoder choices. Nothing is filled in.
  - A ZIP with no overlap rows is `available: true` with empty lists.
  - The unincorporated part of a ZIP (`layer='place'`, a county's id) is named "&lt;County&gt; (unincorporated)".
  - A row whose jurisdiction has no name in `jurisdictions` is left out, never shown under a made-up name.
  - A ZIP that isn't 5 digits (or ZIP+4) is a 400. The ZIP isn't logged or put on a trace span.
  - Tests: `tests/test_api_zip_lookup_route_2927.py`.

- **District counts (2026-12-16, round 6):** when the ZIP has no `special_district:*` overlap rows, the response's
  `special_districts` lists, for each county the ZIP's `county` rows name, `{county_jurisdiction_id, county_name,
  state_code, count}`: how many districts `public.special_districts` lists in that county. A county with none is left
  out. It is the source for the link "Special districts in &lt;County&gt; (N)", which must never call them the
  reader's own districts: a district's county is its mailing address, not its service area. A ZIP with district
  boundary rows, with no county row, or on a database without `special_districts` gets an empty list, and a failing
  count never fails the lookup. The ZIP is not sent to the count query.

Contract additions (cloud worker 2, 2026-12-16): the response gains `available` (boolean, default `true`), the same
pattern as the meeting-bill routes, so the client can tell "mart not built" from "ZIP not covered"; and
`special_districts` (a list, default empty; round 6).

## The UI (2026-12-16)

`AddressLookup` (ZIP mode) calls `GET /api/lookup/zip/{zip}` through `fetchZipLookup` (`web_app/src/utils/zipLookup.ts`)
after the geocoder lookup, which still supplies the state, county and coordinates.

- `available: true` with `questions`: `ZipSplitQuestions` shows one question per split layer. A place split into a city
  and the county's unincorporated part reads "Is your home inside Tuscaloosa city limits?" with the two choices; a
  multi-city ZIP reads "Which city is your home in?" with one button per city. Each choice shows its real
  `population_share` as a percent ("62% of ZIP 35401"; a share under 1% shows `<1%`, never 0%). When every question is
  answered the place is saved: an "(unincorporated)" answer is county-only, a school district answer fills
  `school_board`.
- **The school district question is opt-in (owner, 2026-12-18, #4674).** When the ZIP splits school districts, the
  picker shows an "Also choose my school district" box under the town question, unticked. While it is unticked the
  school district question is hidden: the reader answers the town, then Find My Community saves it with no
  `school_board`. Ticking the box shows the school district question, and the place is saved once both are answered.
  A ZIP split only by school district shows just the box, and Find My Community goes on without one. A ZIP with one
  school district still fills `school_board` with no question.
- `available: true`, no questions, a resolved `place`: saved with no question.
- `available: false`, a failed call, or no resolved place: the geocoder choices behave exactly as before. No share is
  invented.
- The ZIP is used for the request only; it isn't stored or logged with an identity.
- The found-place card's School District tile shows `school_board` only, the resolved or answered `school_district`
  layer. With no school district it is left out; it never names a district after the city (#4105, `SchoolDistrictTile`).
- Tests: `web_app/src/components/ZipSplitQuestions.test.tsx`, `web_app/src/components/AddressLookup.test.tsx`.

## Special districts in a county (2026-12-16, round 7)

When the lookup sends `special_districts` (no district boundaries for the ZIP), the found-place card lists one link
per county: "Special districts in &lt;County&gt; (N)", N being the real count from the response. The label never says
"your" districts. Each link opens `/jurisdictions?levels=special_district&state=<XX>&district_county=<county id>`.

- `GET /api/search?types=jurisdictions&district_county=<county jurisdiction_id>` lists only the special districts
  whose `county_jurisdiction_id` is that county (the county of the district's mailing address, the same rule as the
  count). Like a function filter, it returns districts only. `filters.district_county` echoes the id and
  `filters.district_county_name` names the county from the matched districts (`null` when none matched).
- The Places page reads `district_county` from the URL and keeps it across paging, function picks and level toggles
  that keep Special Districts. Its headline reads "Special districts in &lt;County&gt;, &lt;State&gt;" with no
  statewide total (the function counts are statewide), says the list is by mailing address, and an "All of
  &lt;State&gt;" button broadens to the whole state. With no matching district the county isn't guessed: the headline
  says "the chosen county".
- Tests: `tests/test_api_district_county_filter_2927.py`, `web_app/src/utils/zipLookupDistricts.test.ts`,
  `web_app/src/pages/JurisdictionsSearchDistrictCounty.test.tsx`.

## The table (2026-12-17)

`public.zip_jurisdiction_overlap` (dbt mart; 203,374 rows, 50 MB): one row per `zcta` × `layer` × `jurisdiction_id`, with
`population`, `zip_population`, `population_share numeric(5,4)`, `place_basis` and `source_year`.

- **Key:** (`zcta`, `layer`, `jurisdiction_id`). The layer is part of it because a county can be both a ZIP's `county` and the
  `place` of its homes outside any city. The issue's first contract left it out.
- **Source:** every Census 2020 block, with its ZIP area, city, town, school district and population, loaded by
  `python -m ingestion.census.zcta_blocks` into `bronze.bronze_census_block_2020` (8,189,015 rows, 2.3 GB). The loaded blocks
  add up to 331,449,281 people in the 50 states and DC, the Census total, plus 3,285,874 in Puerto Rico. Public domain.
- **`place` is the most local general government:** the city when it is one, else the town or township in the 12 states where
  they govern (CT, ME, MA, MI, MN, NH, NJ, NY, PA, RI, VT, WI), else the city a county is merged with (Nashville,
  Louisville), else the county. An unincorporated Census place ("CDP") is never an answer, because it has no government.
- **Connecticut:** the blocks carry its old counties. A block takes the planning region of its town, matched by the town's own
  code.
- **School district:** the unified district, else the elementary one. A separate high school district is left out.
- **How often it asks:** 42% of ZIPs have one town with no question, 82% one county and 64% one school district.
- 8,569 people live in blocks with no ZIP area, and a ZIP used only for PO boxes or one building has no ZIP area
  at all. For those the site falls back to the geocoder.

## A place by its name (2026-12-17)

`GET /api/places/lookup?state=&city=` and a favorite place use one rule (`NAMED_PLACE_ORDER`, `api/place_scope.py`):

- A city or town that governs comes first. In New England a village (a Census place with no government) often shares its
  town's name. Of 1,246 such pairs, the towns hold 1,213 of our meetings and the villages 7, yet the name opened the village.
- A city merged with its county is found by its everyday name. "Nashville" used to find nothing, because the record is called
  "Nashville-Davidson metropolitan government (balance)".
- 3,710 town names repeat within their state, so the site saves the place's `jurisdiction_id` beside its name and opens that.

## Home's box (2026-12-17)

`findTown` (`web_app/src/utils/findMyTown.ts`) asks this table first, so a ZIP we know is never sent to the geocoder. It asks
only about the town; the school district question stays in the place picker.

A choice has a `label` when its name alone is unclear: "Ypsilanti charter township" beside "Ypsilanti", or "Monroe (town)".

The ZIP is masked in the access log and in request traces (`/api/lookup/zip/***`, `core_lib.redact`).

## Special districts by boundary (2026-12-23, #2928)

`public.zip_special_district_overlap` (dbt mart; 9,058 rows): one row per `zcta` × `jurisdiction_id`, with `population`,
`zip_population`, `population_share` and `source_year`. The response lists them in `districts_by_boundary`, largest share
first, each with its name, function, share and `covers_zip` (at least 95% of the ZIP's people live inside it). A district
holding under 1% of the ZIP's people is left out of the response.

- **Its own table, not a layer of `zip_jurisdiction_overlap`.** The issue's contract put districts in that table. They
  don't fit: the governments of a layer divide a ZIP's people, while districts overlap, and a special district isn't in
  `jurisdictions` (#2880), so the foreign key has to point at `special_districts`.
- **How people are placed:** a Census 2020 block counts as inside a district when its Census inside point is. The points come
  from the geographic header of the 2020 redistricting files (`python -m ingestion.census.block_points`, public domain).
  A block the boundary cuts through counts wholly on one side, so shares near a boundary are close, not exact.
- **Coverage is partial:** 2,077 districts across 2,597 ZIPs: Colorado (1,527 districts, 524 ZIPs), Texas (105, 1,557) and Washington (445, 516).
  An empty list means we hold no boundary, never that a ZIP has no special districts. The county links stay beside it.
- **Dates differ:** people are from 2020, Colorado's boundaries from December 2026, Washington's from November 2025, and
  Texas's from 2002 to 2019.

## Not built yet

- A place on the site that shows `districts_by_boundary`. The API returns it; no page reads it yet.
- Boundaries for the other states ([survey](./special-district-boundaries-survey.md)).

## A community with no government of its own (#5825)

Typing "buhl" used to offer only Buhl, ID and Buhl, MN. Buhl, Alabama has a post office and a ZIP code (35446) but no town
government, and the town search reads governments' names only
([#5825](https://github.com/getcommunityone/open-navigator/issues/5825)).

- **`community_place`** has one row per post office name and state that no place we list has in that state, with the government
  its people live under. The names are the Postal Service's, from the HUD ZIP-county file already in the warehouse.
- **Which government:** the one holding at least 95% of the people of the name's ZIP codes, the same share a ZIP lookup needs. The
  most local one is tried first (often the county, for homes outside any city), then the county. A name split further is left out.
  So is one whose ZIP codes are only post office boxes, which have no residents to place.
- **`GET /api/lookup/community?q=buhl`** returns them, whole or still being typed, with or without a state. It answers
  `available: false` until the table is on that database, and the search then offers towns only.
- **On the site:** the search box and the results page offer "Buhl, AL" with "Community in Tuscaloosa County, Alabama" under it,
  and it opens the county's page. The results page does so in a search of the whole country too. The reader's own state comes first.
