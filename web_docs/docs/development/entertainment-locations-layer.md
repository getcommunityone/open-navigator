---
sidebar_position: 60
title: Entertainment locations layer
description: Venues and parks from OpenStreetMap for the Entertainment map (#3978); what is built and what is left.
---

# Entertainment locations layer (venues and parks)

Date: 2026-12-16. Issue: #3978. Status: bronze loader, API and map layer built. **Load date: not loaded yet.**

## Source and credit

OpenStreetMap, read from a **local bulk extract** (for example a Geofabrik state file exported to GeoJSON with
`osmium export --add-unique-id=type_id`). We never use Overpass or another live query service for this layer.
The data is ODbL. Wherever a place shows, credit: **© OpenStreetMap contributors** (link to
[openstreetmap.org/copyright](https://www.openstreetmap.org/copyright)). Each place links back to its page at
`https://www.openstreetmap.org/<type>/<id>`.

## Tag rules

Code: `packages/ingestion/src/ingestion/osm/entertainment_locations.py` (`classify`). First match wins. A feature
without a `name`, or with `access=private|no`, is skipped.

| `location_kind` | OSM tags |
| --- | --- |
| `music_venue` | `amenity=music_venue`; `amenity=concert_hall`; `amenity=theatre` only with `theatre:type=amphi`/`amphitheatre`/`amphitheater`, or `theatre:genre`/`theatre:type` naming concert or music |
| `arena_or_stadium` | `leisure=stadium`; `building=stadium`; `amenity=arena` |
| `park` | `leisure=park` |

The layer tells music venues from parks by `location_kind`. A plain playhouse (`amenity=theatre` with no concert
tags) is not shown. Stadiums are sports grounds as often as concert grounds; OSM does not say which, so they are
a separate kind rather than counted as music venues.

## What coverage leaves out

OSM is volunteer-mapped. Small or new venues, bars that host bands, and venues tagged only as `amenity=bar` or
`pub` are missing or unclassified. Park tagging varies by county. A count of places is a count of what is mapped,
not of what exists, and must not be compared across places as a trend (see `CLAUDE.md`, trends are shares).
`--state` filters on the `addr:state` tag, which many features lack; real state assignment comes from the dbt
jurisdiction match.

## Bronze table

`bronze.bronze_osm_entertainment_location`, one row per OSM feature, primary key `(osm_type, osm_id)`:
`name`, `location_kind`, `latitude`, `longitude` (point, or area centroid for outlines), `tags` (jsonb subset),
`source_url`, `extract_name`, `extract_sha256`, `first_seen_at`, `last_seen_at`. Created idempotently on write.

```bash
python -m ingestion.osm.entertainment_locations --extract PATH            # dry run
python -m ingestion.osm.entertainment_locations --extract PATH --write    # upsert
```

## API (second slice)

`GET /api/entertainment/locations?bbox=west,south,east,north&zoom=&state=&kind=` (`api/routes/entertainment_locations.py`,
tests in `tests/test_api_entertainment_locations_3978.py`).

- `bbox` and `zoom` are required; `state` (2-letter) and `kind` (`music_venue`, `arena_or_stadium` or `park`) narrow it.
- Places are grouped in the database on a Web Mercator grid of about 60 screen pixels at `zoom`, **separately for each
  kind**, so a group never mixes venues and parks. At most 5,000 groups come back; from zoom 15 every place is its own.
- A group of several places is a `clusters` entry: `location_kind`, `count`, `lat`, `lon`. A single place is a
  `points` entry: `entertainment_location_id`, `name`, `location_kind`, `kind_label`, `town` (the matched
  jurisdiction's name), `state_code`, `source_url` (its OSM page; only `http(s)` links are passed on), `lat`, `lon`.
- Every answer carries `attribution` ("© OpenStreetMap contributors"), `attribution_url` and `coverage_note`, so the
  layer shows the credit and the ⓘ text wherever its dots show.
- Until `public.entertainment_location` is published the route answers 200 with `available: false` and no places. A
  database failure is a 503.
- No meeting count is served yet: it needs the `public_venue` match. It is left out, not sent as 0.

## Map layer (third slice)

The Entertainment map's Show switch has **Venues and parks** (`?layer=venues`, `LAYER_WORDS.venues`), on the national
map and in every state, on the home map and the topic story. Comments stays the default: the dots show only when the
reader picks the layer, and the choice rides in the URL from the national map into a state. No other topic gets it
(`ownLayer`, `ENTERTAINMENT_SLUG`).

- `VenueLayerFrame` (`web_app/src/components/stance/`) draws inside `ChartFrame`. The title is a plain description
  ("Music venues and parks · Georgia"): no count for a whole state is served yet, so the title claims none. The ⓘ shows
  the API's `coverage_note`; the source line is "© OpenStreetMap contributors (ODbL)" linked to the copyright page.
- `VenueClusterMap` asks `GET /api/entertainment/locations` for the visible box at the map's zoom and draws what comes
  back. **Music venues, arenas and stadiums are round dark marks; parks are square amber marks** (`venueColor.ts`), never
  green or red, which mean a side. Each kind merges on its own, so a bubble never mixes the two. The key names exactly
  those marks, plus the shaded states or counties under them (`areaKey`).
- A pin's card gives the name, kind, town and OpenStreetMap link (`lib/venuePopup.ts`). No meeting count yet: it is
  left out, not shown as 0.
- A state's map opens fitted to the state's shape from the atlas the base map already loads (`stateAtlas.ts`), since
  this layer has no per-state bounds endpoint. Until the mart is published the map says "Venues and parks are not
  loaded yet" over the empty base map: never a stand-in dot.
- Test: `web_app/src/components/stance/venueLayer.test.tsx` (Entertainment only, Comments by default, the switch, the
  two marks and their key, the card, the frame and its credit).

**Decision (cloud worker 1, 2026-12-16):** the Show switch, not the Compare menu, carries the layer. The issue says
"Compare menu", but every other locations layer (data centers, cameras, shelters, job centers, health centers, crashes)
is on the Show switch, and the Compare menu picks whose readings colour the map. One place for locations keeps the
map's controls consistent.

## Still to build

1. The run: obtain a state extract, load it, record counts and the load date here.
2. dbt mart `entertainment_location` (one row per place): `entertainment_location_id` text PK (`osm:<type>/<id>`),
   `name`, `location_kind`, `latitude`, `longitude` double precision, `jurisdiction_id` (FK, point-in-polygon
   match), `state_code`, `state`, `venue_id`, `source_url`, `loaded_at`; with tests and constraints.
3. A meeting count per place, once the mart carries `venue_id` (from `public_venue`).
4. ~~Map layer `?layer=venues`~~ (third slice, above).
