---
title: DeFlock license plate reader cameras
sidebar_label: DeFlock ALPR cameras
description: How CommunityOne Navigator loads DeFlock's map of license plate readers (Flock Safety and other brands), and how to credit it.
---

# DeFlock license plate reader cameras

[DeFlock](https://deflock.org/) maps automated license plate readers (ALPRs): Flock Safety cameras and other brands.
Volunteers add each camera to [OpenStreetMap](https://www.openstreetmap.org/) as an element tagged
`surveillance:type=ALPR`. DeFlock's map publishes the whole set as one GeoJSON file,
`https://data.dontgetflocked.com/cameras.geojson.gz`. We load that file into the warehouse so the Flock and plate
reader topic can show where cameras are. Issue: [#2225](https://github.com/getcommunityone/open-navigator/issues/2225).

## Credit and license

The data comes from OpenStreetMap and is licensed under the [ODbL](https://opendatacommons.org/licenses/odbl/).
Wherever it shows, credit **"© OpenStreetMap contributors"** and link **DeFlock**. Every row keeps its OSM type, id and
version, and the staging view builds `osm_url`, so each camera links back to its source record.

## Privacy

The cameras are fixed public infrastructure. The `operator` tag names the agency or business that runs a camera (for
example a police department), never a private person. We store nothing personal.

## Pipeline

| Step | What | Grain |
|---|---|---|
| `python -m ingestion.deflock.cameras` | downloads the file to `data/cache/deflock/cameras.geojson`, then upserts `bronze.bronze_deflock_alpr_camera` | one row per OSM element |
| dbt source `bronze.bronze_deflock_alpr_camera` | declared in `dbt_project/models/staging/_staging.yml`, with freshness (warns after 14 days) | as bronze |
| dbt `stg_deflock_alpr_camera` (staging view) | typed columns: `camera_id`, `brand`, `operator`, `direction_degrees`, `mount_type`, `surveillance_zone`, `osm_url`, `is_listed` | as bronze |

**Keys.** Bronze has primary key (`osm_type`, `osm_id`). In staging, `camera_id` is `osm_type/osm_id` (for example
`node/31431226`) and is tested `unique` and `not_null`.

**Re-runs.** The loader downloads once per run and identifies itself as `open-navigator`. `first_seen_at` is kept and
`last_seen_at` moves to each load that lists the camera. A camera that leaves DeFlock's file keeps its row with an
older `last_seen_at`, and `is_listed` turns false. The loader refuses a file with fewer than half the cameras of the
last load, since that's more likely a truncated download. `--force` loads it anyway.

Options: `--no-download` loads the cached file, `--dry-run` parses without writing, and `--dsn` writes somewhere other
than the local warehouse. Neon variables are never read.

## Refresh schedule (#2263)

DeFlock's map changes daily, so the `/nightly-crawl` flow (step 2d, `.claude/commands/nightly-crawl.md`) refreshes it
every night:

1. `python -m ingestion.deflock.cameras` downloads the file and upserts bronze. It logs the camera count.
2. Only on exit 0, `dbt build --select stg_deflock_alpr_camera alpr_camera` (by name, never a `+` selector).
3. `dbt source freshness --select source:bronze.bronze_deflock_alpr_camera` then passes, because `last_seen_at` moved.

A truncated file (under `--min-ratio`, default 0.5, of the last load's cameras) exits 4 and skips the build, so the
served layer keeps the last good camera set. The refresh runs on the local warehouse only; publishing to Neon is a
separate step that waits for the owner.

## First load (2026-12-06)

| Measure | Count |
|---|---|
| Cameras | 148,183 |
| Brand tagged | 141,246 |
| Flock Safety | 117,715 |
| Operator tagged | 23,555 |
| Direction tagged | 146,301 |

## Placed in states, counties and cities (#2229)

| Step | What | Grain |
|---|---|---|
| `python -m ingestion.census.boundaries` | Census 1:500k state, county and place polygons (2025, public domain) from `data/cache/census/shapefiles/` into `bronze.bronze_census_boundary` as PostGIS geometry | one row per (layer, vintage, geoid) |
| dbt `stg_census_boundary` (staging view) | the newest vintage per layer | one row per (layer, geoid) |
| dbt `alpr_camera` (gold, published to `public`) | each listed or unlisted camera inside a U.S. state polygon, with `state_code`, `state`, `county_geoid`, `county_name`, `county_jurisdiction_id`, `place_geoid`, `place_name`, `place_jurisdiction_id`, `jurisdiction_id` | one row per `camera_id` |

**PostGIS.** The warehouse needs the `postgis` extension (`sudo apt install postgresql-17-postgis-3`; the boundary
loader runs `CREATE EXTENSION IF NOT EXISTS postgis`). The geometry stays in bronze and staging. `alpr_camera` holds
plain latitude and longitude, so `public` and Neon don't need PostGIS.

**Placement.** A camera's county and place are the Census polygons its point falls in (`ST_Intersects`). Our
jurisdictions share the Census GEOID (county: 5 digits; city: the 7-digit place GEOID). `jurisdiction_id` is the city
when the camera is inside one, else the county. A point on a shared border takes the lowest GEOID. Cameras outside every
state polygon are left out.

**Keys.** Primary key `camera_id`. Foreign keys `jurisdiction_id`, `county_jurisdiction_id` and
`place_jurisdiction_id` → `jurisdictions`. ODCS contract: `dbt_project/contracts/alpr_camera.odcs.yaml`.

## On the map

Two API routes serve the map:

- `GET /api/alpr-cameras/clusters?bbox=west,south,east,north&zoom=&state=` (#2308) clusters the cameras in the visible
  box in the database. It groups them on a Web Mercator grid of about 60 screen pixels at that zoom
  (`60 × 360 / (256 × 2^zoom)` degrees), so cells look square on the map. Each cell comes back with its camera count and
  the mean position of its cameras. A cell holding one camera also carries that camera's `id`, `brand` and `operator`, plus (#2954) `facing` (every way it faces, whole degrees from north, from `alpr_camera.facing_degrees`; null when unmapped), `mount_type`, `place_name`, `county_name`, `state_code` and `last_seen` (the date of DeFlock's newest file that listed it).
  A response holds a few hundred features at most, whatever the zoom, and the API caches each view for ten minutes.
  When the box holds 500 cameras or fewer (`INDIVIDUAL_MAX`), every camera comes back on its own whatever the zoom, and
  the response says `individual: true` (#3492). A cell of several cameras carries their bounds (`west`, `south`, `east`,
  `north`). Every response names its street-level zoom, `individual_zoom` (17, `INDIVIDUAL_ZOOM` in the route): from
  there every camera comes back on its own. The camera map reads it from the response for its street-level view and as
  the deepest a click zooms, instead of keeping its own copy (#2413).
- `GET /api/alpr-cameras/counties?state=` (#3492) gives each county's listed cameras, their mean position and bounds,
  for a state map's county bubbles (61 rows for Alabama on 2026-12-13, Jefferson County the largest at 797).
- `GET /api/alpr-cameras/states` gives each state's listed cameras, their mean position and their bounds (53 rows).
  A state's map opens fitted to those bounds without loading any cameras first.

The browser never receives every camera. 148,000 points are several megabytes and took over a minute to cluster in a
page, so all clustering happens on the server.

On the license plate readers topic, the national and state maps' **Show** switch offers **Comments | Camera
locations** (`?layer=cameras`), the same pill toggle as the data center maps.

**Since 2026-12-16 (#3978)** the national map and a state open on the same state and county shapes as the data center
sites: one counted circle per state, then counted marks on the state's counties. Clicking a mark opens the street map
described below at that spot. The street map also still opens first for a state with no meetings placed on the map. See
[One shape map for every locations layer](../development/entertainment-locations-layer.md#one-shape-map-for-every-locations-layer).

- **Panning and zooming:** the map asks for clusters after each pan or zoom. It asks for its view padded by half its
  size each way, so cells cut by the edge of the box stay off screen. A numbered bubble shows how many cameras are in
  that cell, and clicking it fits the map to those cameras (a bubble merged on screen from several cells zooms in two
  steps). A pin is a single camera, drawn as a camera teardrop in the shape of a
  data center site's street pin (#2954). Bubbles, pins, cones and the key share the maps' slate green (`SITE_INK`, the
  data center bubbles' colour; #2976). Its card shows the brand and operator tags, which way it faces in plain words
  ("Faces south") with a small compass and the degrees under it, where it is, what it's mounted on, the date of the
  DeFlock file that listed it, a **See it in Street View** link (Google Maps at the spot, looking the way the camera
  faces; imagery can be years old) and its OpenStreetMap record. A camera whose direction isn't mapped says "Direction
  not mapped" and gets no cone.
- **Which way it faces (#2954):** from zoom 16 in (a few blocks across), each camera whose direction is mapped gets a
  cone on the ground for every way it faces. The cone is drawn in metres, so its bearing is true at every zoom and
  latitude. Only the bearing is data (DeFlock's `direction`, `directions` list or compass word, combined in
  `facing_degrees`, 147,000 of 148,000 cameras); the cone's 40 m reach and 50° width are a drawing, not the camera's
  measured view, and the key says so.
- **One click to the street (#3492):** owner, 2026-12-13: "only lowest location level is street view - currently have to
  click 5 times". A state's map opens on one bubble per county with its count, the high-level view the data center
  layer has. Clicking a county fits the map to its cameras; with 500 or fewer in view (2,337 of the 2,384
  counties with cameras on 2026-12-13) they come back as pins straight away. A bigger county shows group bubbles, and each click fits
  its group. Zooming back out to the state's zoom brings the county bubbles back. Street view (pins, cones, "N cameras at
  this one spot") is unchanged. Code: `cameraDrill.ts`, `CameraClusterMap.tsx`.
- **National and state:** the same map at a different scope. The national map counts every camera. A state's map counts
  only that state's cameras (`state=`), matching its title.
- **Zoom limits (#2279):** the national map can't be zoomed out past the country it opens on, and a state's map no more
  than one step past the state, so the bubbles never shrink into a world map. Bubbles and pins are round on every page
  (the site theme squares corners; `.map-pin-round` is exempt in `styles/folio.css`). The camera and data center maps
  share these pieces (`clusterMap.tsx`, `clusterMapMath.ts`).

Where no public comment took a side, or no meeting in the state can be placed, the map opens on camera locations and
says why. The credit "© OpenStreetMap contributors · DeFlock (ODbL)" shows under the map.
