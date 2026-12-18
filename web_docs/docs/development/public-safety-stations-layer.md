---
title: Public safety stations layer
description: Fire, EMS and police stations from the USGS National Structures Dataset on the Fire and EMS and Police staffing maps (#4220), where they come from, how they are placed and what they leave out.
sidebar_label: Public safety stations layer
---

# Public safety stations layer (fire, EMS and police)

Date: 2026-12-18. Issue: [#4220](https://github.com/getcommunityone/open-navigator/issues/4220). Status: loaded on the
local warehouse, with the API and the map layer built.

## Source and credit

The U.S. Geological Survey's The National Map, **National Structures Dataset**, read from its structures service
(`https://carto.nationalmap.gov/arcgis/rest/services/structures/MapServer`):

| Layer | What it holds | Stations read 2026-12-18 |
| --- | --- | --- |
| 16, Fire Stations/EMS Stations (FCode 74026) | fire and EMS stations, under one code | 52,001 |
| 18, Police Stations (FCode 74034) | police stations | 18,189 |

Federal data, public domain. Wherever a station shows, credit **U.S. Geological Survey, The National Map**. Each record
carries its own update date (`loaddate`); some are years old, and the card shows it.

HIFLD's Local Law Enforcement Locations is already in bronze (23,486 records, `stg_hifld__location`), but it has no
fire stations. The issue's other candidate, HIFLD Open's fire and EMS file, is an archived 2025 copy on DataLumos. One
source for both kinds keeps the fields and dates the same.

## How it is loaded

```bash
python -m ingestion.usgs.structures                  # both layers, the whole country
python -m ingestion.usgs.structures --layer police --state AL --dry-run
```

`packages/ingestion/src/ingestion/usgs/structures.py` reads 1,000 records a page in OBJECTID order, 2 seconds apart, as
`open-navigator`: about 70 pages and 4 minutes in all. A dropped connection is tried once more after 30 seconds; a 403
or 429 stops that layer and keeps the last read. Each station lands in `bronze.bronze_usgs_structure`, keyed by
`(layer_id, feature_id)`, where `feature_id` is USGS's permanent identifier, so a refresh updates a station in place.

## Models

- `stg_usgs__structure`: each layer's latest read, one row per station with a point.
- `public_safety_station` (mart, published to `public`): one row per station inside a U.S. county.
  - Key `public_safety_station_id` = `usgs:<permanent identifier>`.
  - `station_kind` is `fire_ems` or `police`. USGS doesn't tell fire from EMS, so neither do we.
  - Placed by point in polygon on the Census boundaries, as the entertainment layer is: `jurisdiction_id` is the city or
    town the point is in, else the county; `county_jurisdiction_id` is the county. Both are foreign keys to
    `jurisdictions`.
  - `state_code` and `state` come from the county.
  - `source_updated_on` is USGS's date for the record.

## API

- `GET /api/public-safety/station-clusters?kind=fire_ems|police&bbox=&zoom=&state=`: stations grouped on the server by
  map cell, as the camera and health center layers are (`api/routes/public_safety_station_points.py`).
- `GET /api/public-safety/station-states?kind=fire_ems|police`: each state's count and bounds.

## On the map

The "Stations" layer shows on the **Fire and EMS** map (fire and EMS stations) and the **Police staffing** map (police
stations). It stays off until the reader picks it, and only one layer shows at a time. A station's card gives its name,
address, the date USGS last updated it, directions, and "In an emergency, call 911."

## What it leaves out

- **Phone numbers.** The source has none, so the card shows none.
- **Coverage.** A count is what USGS lists, not every station that exists. It must not be compared across places as a
  trend (see `CLAUDE.md`, trends are shares).
- **Service areas.** Which station serves an address isn't in the source.
