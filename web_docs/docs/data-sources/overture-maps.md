---
title: "Overture Maps and Layercake: parks, bike paths and parking"
description: "Parks, playgrounds, bike paths and lanes, parking, bus stops and sports fields from two free bulk files made from OpenStreetMap."
tags: [data-sources, maps, parks, parking]
---

# Overture Maps and Layercake: parks, bike paths and parking

**Where people can park, walk, ride and play, for My block**

Volunteers map parks, paths and parking in OpenStreetMap. Overture Maps and OpenStreetMap US publish that map as bulk files. We
take only the parts a resident asks about, for the United States.

:::info At a glance
| | |
|---|---|
| **Provider** | [Overture Maps Foundation](https://docs.overturemaps.org/) and [OpenStreetMap US (Layercake)](https://openstreetmap.us/our-work/layercake/), from OpenStreetMap contributors' data |
| **Coverage** | United States. As complete as volunteers have made it |
| **Update cadence** | Overture monthly; Layercake from time to time |
| **License** | [ODbL 1.0](https://opendatacommons.org/licenses/odbl/) |
| **Cost** | Free, no key |
| **Access method** | Bulk GeoParquet files; DuckDB reads only the parts that cover the United States |
| **Our pipeline** | `ingestion.osm.outdoors` · `bronze.bronze_overture_outdoor_place` · `stg_overture__outdoor_place` · `outdoor_place` |
:::

## Data available

| Field | Description | Type |
|---|---|---|
| **kind** | park, playground, dog_park, nature_reserve, sports_field, bike_path, bike_lane, bike_parking, parking, bus_stop or ev_charging | `text` |
| **name** | As mapped. Most parking areas and playgrounds have none | `text` |
| **parking_spaces** | Car spaces, only where a mapper recorded a whole number | `integer` |
| **length_m**, **line_geojson** | Length and line of a bike path or lane | `double precision`, `text` |
| **block_group_geoid**, **tract_geoid**, **zip**, **jurisdiction_id** | Where its middle point is | `text` |

- **Grain:** one row per mapped feature and kind inside a U.S. Census block group.
- **Primary key:** `outdoor_place_id`
- **Joins to:** `jurisdictions` on `jurisdiction_id` and `county_jurisdiction_id`

A path counts as a bike path when it is mapped as a cycleway, or is a shared path signed for bikes. A lane is a painted lane or a
separate track beside a road; a shared-lane arrow is not a lane.

## How we ingest it

```bash
python -m ingestion.osm.outdoors           # cut the U.S. extracts into data/cache/osm and count them
python -m ingestion.osm.outdoors --write   # and load them into bronze
```

- **Lands in:** `bronze.bronze_overture_outdoor_place` → `stg_overture__outdoor_place` → `outdoor_place`
- **Refresh:** by hand, once a month at most. The source's freshness check warns after 60 days. A layer already cut for a release
  is not read again, and nothing is removed from bronze: staging reads each layer's newest load.
- **Not used:** Geofabrik's extracts. Its robots.txt bars crawlers from the `.osm.pbf` files.

## Coverage & known gaps

- A count is what volunteers have mapped, not what exists. Coverage differs by town, so never compare towns by it.
- About 1 parking area in 18 records its number of spaces (96,701 of 1,756,468 in the December 2026 release, with parts of Canada
  and Mexico in the box). Where none is recorded we say so. We never work one out from the size of the lot.
- Bike lanes are undercounted: the bulk file has no column for lanes mapped as "on both sides" in one tag. We haven't measured
  how many that leaves out.
- Places marked private or closed to the public are left out.
- A path or a large park is placed by its middle, so it counts for one neighborhood even when it crosses several.

## Licensing & attribution

Show **"© OpenStreetMap contributors, Overture Maps Foundation"** wherever a place shows
([Overture's attribution page](https://docs.overturemaps.org/attribution/)).

## Related

- [Citations](./citations.md)
- [My block: what is around a reader](../development/my-block-around-you.md)
- [Venues and parks on the Entertainment map](../development/entertainment-locations-layer.md)
