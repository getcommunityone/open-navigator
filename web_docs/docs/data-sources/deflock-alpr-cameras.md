---
title: DeFlock license plate reader cameras
sidebar_label: DeFlock ALPR cameras
description: How Open Navigator loads DeFlock's map of license plate readers (Flock Safety and other brands), and how to credit it.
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

## First load (2026-12-06)

| Measure | Count |
|---|---|
| Cameras | 148,183 |
| Brand tagged | 141,246 |
| Flock Safety | 117,715 |
| Operator tagged | 23,555 |
| Direction tagged | 146,301 |

## Not yet

The cameras aren't in `public` or on the site yet. A served mart that adds `state_code`, `state` and `jurisdiction_id`
(from a point-in-polygon join) is [#2229](https://github.com/getcommunityone/open-navigator/issues/2229).
