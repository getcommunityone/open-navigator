---
sidebar_position: 34
title: Data center sites
description: Where CommunityOne Navigator's data center sites come from (Epoch AI, CC BY 4.0), how status is worked out, and why a dropped site stays visible (DC-4.1).
---

# Data center sites

[DC-4.1](https://github.com/getcommunityone/open-navigator/issues/249) shows the data center sites in a state with
their status and source. It is part of the
[Data Center Accountability epic](https://github.com/getcommunityone/open-navigator/issues/236).

## In short

- **Sources**, both CC BY 4.0 and credited on every row (`source`, `source_name`, `source_url`, `attribution`) and on
  each card:
  - [Epoch AI, AI data centers](https://epoch.ai/data/data-centers): the largest AI data centers, with street addresses.
    Epoch includes planned sites only once they are under construction and likely to finish.
  - [US Data Center Registry](https://suedatacenters.org/data-centers/data) (SueDataCenters.org, base data from
    [Compute Atlas](https://www.compute-atlas.com)), since [#958](https://github.com/getcommunityone/open-navigator/issues/958):
    about 2,300 US data centers with city, county, approximate coordinates and the registry's own status. Its crypto
    mines are left out. It gives no primary source per record, only a source count, so these rows are registry records,
    credited as such.
- **One site, one row.** A registry record joins an Epoch site only when, in the same state, their names are equal once
  normalised ("Google Cedar Rapids Data Center Campus" = "Google Cedar Rapids") and the pairing is one-to-one. Anything
  else is its own site; a close-but-unequal name never merges. In a trial, a looser rule paired "Google New Albany" with
  fifteen different New Albany facilities. `data_center_site_source` keeps every source record of a site, with its own
  URL.
- **Status:**
  - Epoch: worked out from its dated rows (planned, under construction, or operating).
  - Registry: its own word, mapped (operational → operating; proposed and permitted → planned; cancelled →
    **cancelled**), with the word kept in `source_status`. "Cancelled" appears only where the registry publishes it.
- **A site its source stops listing stays visible** as "No longer listed by the source", with its last-seen date and
  last known status.
- **Matching by name stays on Epoch sites for now.** Projects, agenda items, meeting mentions and the governments near a
  site read `source = 'epoch'` only, so 2,300 more names can't produce false matches or fan out decisions. Widening
  them is [#979](https://github.com/getcommunityone/open-navigator/issues/979).

First load (25 Nov 2026):
- Registry: 2,535 records, of which 2,307 are data centers. 24 joined an Epoch site and 2,283 became their own sites.
- `data_center_site`: 2,379 sites. Epoch has 76 operating and 20 under construction. The registry adds 1,086
  operating, 254 under construction, 796 planned and 147 cancelled.
- Every downstream count that reads sites was unchanged by the import.

<details>
<summary>Where each piece lives</summary>

| Step | Where | What it does |
|---|---|---|
| Load | `.venv/bin/python -m ingestion.data_centers.epoch_sites [--no-download] [--file-dir DIR] [--dry-run] [--dsn URL]` | Writes to the local warehouse unless `--dsn` says otherwise; Neon URLs in the environment are ignored (#441). Downloads `data_centers.csv` and `data_center_timelines.csv` to `data/cache/epoch/` and lands each row as JSONB in bronze. Stops with the headers it found if Epoch renames `Name`, `Data center` or `Date` |
| Bronze | `bronze.bronze_epoch_data_centers`, `bronze.bronze_epoch_data_center_timelines` | One row per CSV row per downloaded file. PK `(file_sha256, row_number)`, so reloading the same file adds nothing |
| Staging | `stg_epoch_data_center`, `stg_epoch_data_center_timeline` | Latest record per site, with first/last seen and `is_listed`; dated rows typed with guarded casts |
| Mart | `data_center_site` (public) | One row per site. PK `data_center_site_id`. Status, last known status, power, source and licence |
| API | `GET /api/data-centers/sites?state=&status=&limit=` | The state's sites and counts by status. `city_applied` is always false |
| Page | `/data-centers?state=&city=`, "Sites" | Status in plain words. Dropped sites are dashed and labeled. With a city filter, the page says the list covers the whole state |

</details>

<details>
<summary>How status is worked out</summary>

Epoch's timeline file has one row per site per date, with free-text construction status, buildings operational and
IT power. For each site:

1. The latest row on or before today has buildings operational → **operating**. If that count is blank but the row
   reports IT power above zero, it also counts as operating.
2. A row on or before today, but nothing operational → **under construction**.
3. Only future-dated rows → **planned**.
4. No dated rows → no status ("Status not published").

If the newest download doesn't list the site, the status becomes **no longer listed**, and the result above is kept as
`last_known_status`.

</details>

<details>
<summary>Decisions and why</summary>

- **Epoch AI, not the Brockovich map.** The map's built and under-construction layers come from open data like
  Epoch's, but its proposed and community-reported entries are its own, mostly from residents. Its terms require
  written permission and forbid scraping, so those stay out until the project agrees.
- **State from the address.** Epoch gives a street address, not a jurisdiction. A US address ending in a state code or
  state name gives `state_code`; anything else stays null rather than guessed. There is no city field, so a city
  filter can't narrow sites, and the page says so instead of showing a city label over state data.
- **Old snapshots are kept** in bronze. That's how a site that leaves Epoch's list is noticed and kept.
- **Confidence tags become words.** Epoch marks names `#likely` or `#speculative`; the page shows "(likely)" and
  "(speculative)" so a guess never reads as fact.
- **Proposed sites before the vote** will come from meeting records (agenda items on data center rezonings), which is
  [DC-4.2](https://github.com/getcommunityone/open-navigator/issues/250).

</details>

## Building outlines (#2557)

Each site is a point, and some points sit next to the building rather than on it. `public.data_center_site_structure`
adds the data center building's outline where we can find it with confidence, from FEMA and Oak Ridge National
Laboratory's [USA Structures](https://www.arcgis.com/home/item.html?id=0ec8512ad21e4bb987d7e848d14e7e24) (CC BY 4.0).

- **What we fetch:** only the buildings within 150 m of each site's point, one query per site
  (`python -m ingestion.data_centers.structures`). They land in `bronze.bronze_usa_structure` (one row per building,
  with its outline as PostGIS geometry). Each (site, building) pair goes in
  `bronze.bronze_data_center_structure_candidate`.
- **Which building:** one per site, never a house.
  - The non-residential building the point falls inside (`contains_point`).
  - Otherwise, the nearest non-residential building of at least 20,000 sq ft within 100 m (`nearest_large`).
  - Otherwise none, and the site keeps its point. A guessed outline would be worse than a point.
- **OpenStreetMap outlines (#2642):** `python -m ingestion.osm.data_center_footprints` runs one Overpass query for U.S. ways and
  relations tagged `building=data_center` or `telecom=data_center` into `bronze.bronze_osm_data_center_footprint` (1,739 outlines on
  2026-12-23). dbt `data_center_site_footprint` (one row per site; PK `data_center_site_id`, FK to `data_center_site`) picks the outline
  that contains the site's point (`contains_point`), else the nearest within 200 m (`nearest`, `match_meters`). It fills where USA
  Structures has no match. 448 sites matched on 2026-12-23 (351 contain the point). `GET /api/data-centers/site-points` sets
  `has_structure` from both tables, `GET /api/data-centers/sites/{id}/structure` falls back to `data_center_site_footprint` when USA
  Structures has no match, and `SiteBuildingDialog` draws the outline on the satellite and street views credited
  "© OpenStreetMap contributors" (ODbL).
- **Other point sets (#2564):** `python -m ingestion.structures.near_points --points <set>` is the general form: the
  same query and building table for any point set it names (`data_center_site`, `hospital`). Each set has its own
  candidate table (`bronze.bronze_hospital_structure_candidate` for HIFLD hospitals, keyed by `hifld_hospital_id`).
  Hospital points come from `staging.stg_hifld__location`. The loader keeps every candidate; the mart picks (`hospital_structure`, one row per hospital, keyed by `care_location_id`).
- **Why no data center class:** USA Structures files data centers under Industrial ("High Technology" or "Light") or
  Commercial. So the match uses the site's position, not the building's class.
- **Where it shows:** the satellite view of a single site draws the outline (#2663, below).
  The home map's street drill (#2563) also draws it, for operating sites only, at zoom 15 and closer, fetched per site
  for the sites in view (at most 40 new per view). See [Data stories](../guides/data-stories.md).

## Street addresses (#3482)

The US Data Center Registry, the source of most sites on the map, gives a point and a city, never a street address
(owner, 2026-12-13: "why do these still not have addresses"). Each listed site with a point and no address of its own
gets the nearest street address, looked up once by `python -m ingestion.data_centers.site_address [--state AL]
[--limit N]`:

1. **The matched building's own address** (`usa_structures_building`): USA Structures' `PROP_ADDR` and `PROP_CITY`
   for the building `data_center_site_structure` picked, unless it's residential. Nothing is fetched.
2. **Otherwise, OpenStreetMap Nominatim's reverse lookup** (`nominatim_reverse`), following its usage policy:
   identified as open-navigator, one request at a time, at most one a second, a 403 or 429 stops the run. Only the
   street and the town are kept, never a house number: the nearest address to a site's point can be a neighbour's
   home.

Each site lands once in `bronze.bronze_data_center_site_address` (primary key `data_center_site_id`, with
`address_source`, the point and `fetched_at`), also when nothing was found, so a re-run looks up only sites it hasn't
tried. `public.data_center_site` takes the source's own address first, then the looked-up one, with
`address_approximate` (true for a looked-up address) and `address_source`. `GET /api/data-centers/site-points` serves
both, and selects NULL for them until `data_center_site` is rebuilt with those columns.

The building panel, the site card and the map popup show the address under the site's name. A looked-up address reads
"Near Industrial Avenue, Janesville", with its credit ("Address: © OpenStreetMap contributors (ODbL)", or USA
Structures); a source's own address shows as is.

## The site card and the building outline (#2663)

`GET /api/data-centers/site-points` returns, per site, what the record knows: `county`, `status_as_of`,
`capacity_mw_planned`, `capacity_mw_operational`, `source_count`, `coordinate_precision` and `has_structure` (a row in `data_center_site_structure` or `data_center_site_footprint`). `source_count` and `coordinate_precision` come from the registry record and are null for
Epoch sites. The API selects NULL for them until `data_center_site` is rebuilt with those columns.

The card (`SiteCard.tsx`) shows a field only when it is known, never a blank or a zero: county, "planned as of 30 Oct
2026", capacity ("120 MW planned"), "Reported by N sources" (linked to the source profile) and "Location is
approximate" when `coordinate_precision` is `approximate`.

`GET /api/data-centers/sites/{data_center_site_id}/structure` returns the matched USA Structures outline, or the
OpenStreetMap fallback from `data_center_site_footprint` when USA Structures has no match (GeoJSON
`footprint`, `match_method`, `distance_m`, `square_feet`, `height_m`, `image_date`, `source_url`, `license`,
`attribution`), or 404 when there is no match. "See the building" (#2815) opens a large popup that draws it on the
satellite view or the street map, with the building's square feet and height (`buildingFactLines`) and one line: an
operating site reads "The building at this point" or "Nearest large building, N m from the reported point". A planned,
under-construction or cancelled site reads "The building on this spot today" or "Nearest large building today, N m
away", because what stands there is not the data center. Credit: USA Structures, Oak Ridge National Laboratory and
FEMA (CC BY 4.0).
