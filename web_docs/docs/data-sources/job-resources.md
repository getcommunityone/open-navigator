---
title: American Job Centers
sidebar_label: Job centers
description: How CommunityOne Navigator loads American Job Centers from the U.S. Department of Labor, geocodes them, and shows them on the Jobs and workforce map, with the credits each point needs.
---

# American Job Centers

The warehouse table `job_resource` lists American Job Centers: the places, run with the U.S. Department of Labor, where
people look for work and, in most states, file and are helped with unemployment claims in person. The Jobs and workforce
story map shows them as a **Job centers** layer. Issue:
[#2709](https://github.com/getcommunityone/open-navigator/issues/2709).

## Source

| Source | What it gives | How we load it |
|---|---|---|
| [CareerOneStop: Comprehensive and Affiliate American Job Centers](https://www.careeronestop.org/Developers/Data/comprehensive-and-affiliate-american-job-centers.aspx) (U.S. Department of Labor) | A spreadsheet with one row per center: name, program type (comprehensive or affiliate), address, phone, email and web page, and a status column. It also lists each center's veteran, business and youth service representatives and a latitude and longitude. | `python -m ingestion.careeronestop.job_resources` |

**The owner refreshes the file by hand.** CareerOneStop serves a bot check, which we never pass, so the loader does not
download anything. Download `XLS_AJC_Data_ACC.xlsx` in a browser, save it to `data/cache/careeronestop/`, and run the
loader (`--file` names another path; `--dry-run` only counts). The loader reads the workbook with the standard library
and lands one row per center in `bronze.bronze_job_resource_raw`, with the file's date in `source_file_date`.

## What is served and what is not

- **Bronze keeps the whole file**, the representatives' names and contacts and the file's coordinates included.
- **Served** (the `job_resource` model, the API and the map): the center's name, type, address, city, state, ZIP, phone and
  web page. Never the veteran, business or youth representatives.
- **The file's latitude and longitude are not served.** They come from geocodio under its license. We place each center
  ourselves from its public address.
- Centers the file marks closed are left out.

## Placing the centers

`python -m ingestion.geocode.backfill_job_resources` writes one row per center to
`bronze.bronze_job_resource_geocode` (`resource_id` is `ajc:<ID>`):

1. **US Census batch geocoder** for every center without a row.
2. **OpenStreetMap Nominatim** for the Census misses only, one request at a time and at most one a second, as
   `open-navigator` ([usage policy](https://operations.osmfoundation.org/policies/nominatim/)). Every answer is cached,
   a no-match included, so nothing is asked twice. A 403 or 429 stops the pass. More than 2,000 leftovers and the pass
   does not run (`--max-nominatim`). An answer is kept only when Nominatim's state is the center's own state;
   otherwise it is recorded as `state_mismatch` and the center stays unplaced. The client is reusable:
   `ingestion.geocode.nominatim`.

A center that neither geocoder places has no point and is not on the map, and is never guessed.

## Credits

Anywhere the layer shows its source, it credits the U.S. Department of Labor, CareerOneStop. A center placed by Nominatim
also carries **Geocoding © OpenStreetMap contributors**, linked to
[openstreetmap.org/copyright](https://www.openstreetmap.org/copyright) (OpenStreetMap data is ODbL). The API says which
points those are (`geocode_source`).

## API and the map

`GET /api/job-resources/points?state=XX` returns `{ points, total, source, available }`. Each point has `resource_id`,
`name`, `resource_type`, `city`, `state_code`, `latitude`, `longitude`, `phone`, `website_url`, `address` and
`geocode_source`. With no state it returns the whole country. A relation not published yet answers 200 with
`available: false`.

`GET /api/jobs?jurisdiction_id=&state=&radius_miles=&limit=` ([#2356](https://github.com/getcommunityone/open-navigator/issues/2356))
answers "where can I get job help near this place?" for `find_help(need=jobs)`. With `jurisdiction_id` it returns the
centers nearest the place's centroid in `public.jurisdictions`, within `radius_miles` (default 50, at most 200),
nearest first, each with `distance_miles`; an unknown place is a 404. With `state` it returns that state's centers by
name. `limit` defaults to 10, at most 50. Each row in `jobs` has `resource_id`, `name`, `resource_type`, `address`,
`city`, `state_code`, `phone`, `website_url`, `distance_miles`, `source`, `source_url` and `source_updated_at`. An empty
list comes with `empty_reason` in plain words (no center within the radius, no location for the place, none in the
state), and nothing is invented. Decision (2026-12-15, on #2356): this reads `job_resource`, not `job_claim`, which holds
what speakers said a data center would bring and is not a job listing.

On the map the layer is picked with the layer switch (`?layer=jobs`) on the Jobs and workforce topic only. It draws like
the data center and shelter layers: one counted circle per state nationally, numbered clusters on a state map that zoom
in, then single centers with a card showing name, type, address, phone and web page.

## Unemployment help by state (#3129, first part)

Most states take unemployment claims online or by phone, not at an office, so there is no point to place. The plan is
one row per state in `public.state_unemployment_help` (primary key `state_code`; `state`, `claim_url`, `claim_phone`,
`info_url`, `source_url`, `source_updated_at`), from CareerOneStop's Unemployment Insurance Information download.

`GET /api/jobs/unemployment-help?state=XX` returns that state's row, or `null`:

- `null` when the state has no row, when the row has neither a claim site nor a phone line, or while the table isn't
  published. The map then shows no **File for unemployment** line, never a guessed link or number.
- Links are served only when they are `http(s)`.

Still to do under #3129:

- the loader (`python -m ingestion.careeronestop.unemployment`) and a record of the download's terms. CareerOneStop
  serves a bot check, so the file is downloaded by hand, as the job center file is;
- the dbt model;
- the map line on a drilled state and on the hovered state's card;
- marking job centers that offer unemployment help, only where the job center file lists that service.

## Loaded on 8 December 2026

| | Centers |
|---|---|
| In the file | 2,139 |
| Marked closed (left out of `job_resource`) | 9 |
| In `job_resource` | 2,130 |
| Placed by the Census geocoder | 1,873 |
| Placed by Nominatim | 136 |
| Not placed | 121 |

## Not here yet

**Job clubs.** The Department of Labor lists them
([Job Clubs data](https://catalog.data.gov/dataset/job-clubs-data)), but the record has no downloadable file; the
CareerOneStop web service is "available upon request". The `job_club` type is reserved in `resource_type`, and no row has
it. Tracked in [#2718](https://github.com/getcommunityone/open-navigator/issues/2718).
