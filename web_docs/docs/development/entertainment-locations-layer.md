---
sidebar_position: 60
title: Entertainment locations layer
description: Venues and parks from OpenStreetMap for the Entertainment map (#3978), where they come from, how they are placed and drawn, and what is left.
---

# Entertainment locations layer (venues and parks)

Date: 2026-12-16. Issue: #3978. Status: loaded on the local warehouse, with the API and the map layer built.

## Source and credit

OpenStreetMap, read from **Layercake**, the bulk file OpenStreetMap US publishes
([openstreetmap.us/our-work/layercake](https://openstreetmap.us/our-work/layercake/)): one GeoParquet file of every place
in the world, 4.4 GB. DuckDB reads only the columns and the parts of the file that cover the United States, so the whole
file is never downloaded. We never use Overpass or another live query service for this layer.

The data is ODbL. Wherever a place shows, credit: **© OpenStreetMap contributors** (link to
[openstreetmap.org/copyright](https://www.openstreetmap.org/copyright)). Each place links back to its page at
`https://www.openstreetmap.org/<type>/<id>`.

## What is loaded

OpenStreetMap data dated 2026-12-03, loaded on 2026-12-16.

| | Places |
| --- | --- |
| Read into bronze (the box also takes in parts of Canada, Mexico and the Caribbean) | 194,151 |
| Inside a U.S. county, so on the map | 146,738 |
| Parks | 140,990 |
| Arenas and stadiums | 4,428 |
| Music venues | 1,320 |

Guam and the other Pacific territories are outside the box that is read.

## Tag rules

Code: `packages/ingestion/src/ingestion/osm/entertainment_locations.py` (`classify`). First match wins. A feature
without a `name`, or with `access=private|no`, is skipped.

| `location_kind` | OSM tags |
| --- | --- |
| `music_venue` | `amenity=music_venue`; `amenity=concert_hall`; `amenity=theatre` only with `theatre:type=amphi`/`amphitheatre`/`amphitheater`, or `theatre:genre`/`theatre:type` naming concert or music, or a name containing "amphithea" (Layercake has no `theatre:type` tag) |
| `arena_or_stadium` | `leisure=stadium`; `building=stadium`; `amenity=arena` |
| `park` | `leisure=park` |

The layer tells music venues from parks by `location_kind`. A plain playhouse (`amenity=theatre` with no concert
tags) is not shown. Stadiums are sports grounds as often as concert grounds; OSM does not say which, so they are
a separate kind rather than counted as music venues.

## What coverage leaves out

OSM is volunteer-mapped. Small or new venues, bars that host bands, and venues tagged only as `amenity=bar` or
`pub` are missing or unclassified. Park tagging varies by county. A count of places is a count of what is mapped,
not of what exists, and must not be compared across places as a trend (see `CLAUDE.md`, trends are shares).
`--state` filters on the `addr:state` tag, which many features lack; the state comes from the dbt county match.

## Bronze table

`bronze.bronze_osm_entertainment_location`, one row per OSM feature, primary key `(osm_type, osm_id)`:
`name`, `location_kind`, `latitude`, `longitude` (point, or area centroid for outlines), `tags` (jsonb subset),
`source_url`, `extract_name`, `extract_sha256`, `first_seen_at`, `last_seen_at`. Created idempotently on write.

```bash
python -m ingestion.osm.layercake                                                  # cut the U.S. places out of the bulk file
python -m ingestion.osm.entertainment_locations --extract data/cache/osm/<file>          # dry run
python -m ingestion.osm.entertainment_locations --extract data/cache/osm/<file> --write  # upsert
dbt build --select stg_osm__entertainment_location entertainment_location          # then publish_public_serving
```

## The table: `entertainment_location`

`dbt_project/models/marts/entertainment_location.sql`, published to `public` by `publish_public_serving`.

- **Grain:** one row per OpenStreetMap feature inside a U.S. county.
- **Keys:** PK `entertainment_location_id` (`osm:<type>/<id>`). FK `jurisdiction_id` → `jurisdictions`: the city or town
  whose Census boundary contains the point, else the county. FK `county_jurisdiction_id` → `jurisdictions`. 48 places
  match no jurisdiction and keep a null.
- **Columns:** `name`, `location_kind`, `latitude`, `longitude`, `state_code`, `state`, `source_url`, `loaded_at`,
  `venue_id`, `venue_meeting_count`.

### Venue match (#4135)

`venue_id` (FK → `public_venue`) links a place to a venue named in our meetings, so its card can say how many meetings
name it. `public_venue` has no coordinates, so the match uses the name and the place only:

1. Both names are normalized: lowercase, letters and digits only ("Riverside Park" and "Riverside-Park" are the same).
   A venue's `name_variants` count as its names too.
2. The venue's `jurisdiction_id` must be the place's own jurisdiction (its city or town) or its county.
3. A pair is kept only when it is one to one: a venue with two candidate places, or a place with two candidate venues,
   stays null. An unclear match is no match.

`venue_meeting_count` is the matched venue's `meeting_count` (distinct meetings that name it), copied onto the place so the
API reads one served table (`public_venue` isn't published to `public`). It is null when the place has no match, or when
the matched venue is named in no meeting (a curated seed venue): never 0.
dbt tests: `venue_id` is unique (no venue matches two places) and points to a real `public_venue` row.

How many places matched: not counted yet. The first warehouse rebuild with this model fills it in here. On 2026-12-15
`public_venue` had 431 venues, all in Alabama, so expect a few hundred matches at most, all in Alabama.

## API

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
- A single place's `meeting_count` is its matched venue's meeting count (#4135), or null when it has no clear match:
  never 0 for "no match". Before the mart is rebuilt with `venue_meeting_count`, the route still serves the places, with
  every count null (tests in `tests/test_api_entertainment_venue_match_4135.py`).

`GET /api/entertainment/location-states` gives the counts per state: `states[]` of `state_code`, `total`, `music_venues`,
`arenas_or_stadiums` and `parks`, with the same `available`, credit and coverage fields.

## Map layer

The Entertainment map's Show switch has **Venues and parks** (`?layer=venues`, `LAYER_WORDS.venues`), on the national
map and in every state, on the home map and the topic story. Comments stays the default: the marks show only when the
reader picks the layer, and the choice rides in the URL from the national map into a state. No other topic gets it
(`ownLayer`, `ENTERTAINMENT_SLUG`).

### One shape map for every locations layer

Owner, 2026-12-16, on this layer: "we should use the same shape files and map process we are using for the other tabs."
Venues and parks, deadly crashes, health centers and license plate cameras are drawn on the same state and county shapes
as the data center sites. Before, each of them replaced the shapes with a street map.

- **National map:** the plain states, with one counted circle per state, Alaska and Hawaii included. 1,000 or more is
  shortened ("1.3k"); pointing at it gives the exact number.
- **In a state:** counted marks on the county shapes. The database groups the places; `pointMarks` merges groups that
  would touch and nudges the rest apart so every number can be read. A nudged mark keeps its real position for the
  street map.
- **Clicking a mark** opens the street map over the shapes at that spot, with a "Back to Georgia" button (`PointStreet`).
- **The line by the switch** gives the count in the place shown ("143 music venues, arenas and stadiums and 2,962 parks
  mapped in Georgia."). Its ⓘ says what the coverage leaves out. The credit is under the map.

Code, in `web_app/src/components/stance/`: `pointLayers.ts` has one entry per layer (colours, words, which routes it
reads) and `PointLayer.tsx` draws them. `HomeShapeMap`, `StoryStatesMap` and `StoryCountyMap` use both. A new locations
layer is a new entry there, not a new map. The one exception is `CameraLayerFrame`: a camera topic in a state with no
meetings placed on the map still opens on the street map.

### Venues and parks

- **Music venues, arenas and stadiums are round dark marks; parks are square amber marks** (`venueColor.ts`), never
  green or red, which mean a side. Each kind merges on its own, so a number never mixes the two.
- On the street map, a pin's card gives the name, kind, town and OpenStreetMap link (`lib/venuePopup.ts`). A place
  matched to a venue named in meetings adds "Named in 12 meetings", linked to a search for its name in its state
  (`/search?q=<name>&state=<XX>`). An unmatched place, or a match with no meetings, shows no line: never 0.
- Where `public.entertainment_location` isn't published, the map says "Venues and parks are not available yet" over the
  empty shapes: never a stand-in mark.
- Tests: `venueLayer.test.tsx` (Entertainment only, Comments by default, the switch, the marks, the key, the card, the
  credit) and `pointLayers.test.tsx` (the shared drawing).

**Decision (cloud worker 1, 2026-12-16):** the Show switch, not the Compare menu, carries the layer. The issue says
"Compare menu", but every other locations layer (data centers, cameras, shelters, job centers, health centers, crashes)
is on the Show switch, and the Compare menu picks whose readings colour the map. One place for locations keeps the
map's controls consistent.

## Still to build

1. How many places matched `public_venue`, recorded above after the first rebuild with the venue match ([#4135](https://github.com/getcommunityone/open-navigator/issues/4135)).
2. The live site: the layer says "not available yet" there until the owner next publishes the warehouse.

## Refresh

Run the four commands under "Bronze table" again and update "What is loaded". A place
that has left OpenStreetMap stays in bronze with its old `last_seen_at`, and
staging leaves it off the map. Every load must therefore be the whole country:
a one-state load would take the other states off the map, so the loader refuses `--state` with `--write`.
