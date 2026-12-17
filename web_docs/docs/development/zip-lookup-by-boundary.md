---
title: ZIP lookup by boundary overlap
description: How a ZIP resolves to its city or unincorporated county, county, school district and special districts from Census population overlap, and when the reader is asked a question.
---

# ZIP lookup by boundary overlap

Issue: [#2927](https://github.com/getcommunityone/open-navigator/issues/2927) (epic #2870).

Today `AddressLookup` takes the city from geocoder results (`resolveZipToChoices` in `web_app/src/utils/resolvePlace.ts`).
It can't tell a ZIP wholly inside one city from one that is partly unincorporated, and it can't place special districts.

## The rule (owner, 2026-12-09)

The reader takes an action only when the ZIP has more than one answer. For each layer (`place`, `county`,
`school_district`, `special_district:<function code>`):

- one jurisdiction holds at least **95%** of the ZIP's population → it is resolved, with no question;
- otherwise the reader gets **one question for that layer only**, one choice per jurisdiction, each with its real
  population share (for example "Is your home inside Tuscaloosa city limits?").

The unincorporated part of a ZIP has `layer='place'` and the county's `jurisdiction_id`. A layer with no overlap rows is
neither resolved nor asked; nothing is filled in.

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

## Not built yet

- `zip_jurisdiction_overlap` (one row per `zcta` × `jurisdiction_id`; `layer`, `population_share numeric(5,4)`,
  `population integer`; PK (`zcta`, `jurisdiction_id`)) from Census 2020 block populations and the place, county and
  school district boundaries. Special districts count once their boundaries load (#2928).
- District names from `special_districts` in the overlap once #2928 loads district boundaries.
- Privacy: the ZIP is used, never stored or logged with an identity.
