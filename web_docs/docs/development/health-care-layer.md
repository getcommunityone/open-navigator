---
title: Care locations layer
description: The Access to health care map's locations layer, which draws hospitals, health centers and (after the terms check) addiction and mental health treatment.
sidebar_label: Care locations layer
---

# Care locations layer

Owner issue: [#3128](https://github.com/getcommunityone/open-navigator/issues/3128). It builds on the health center layer
(#2960).

Owner, 2026-12-10: "we definitely want a hospital and service provider map under health care." The Access to health care
map's locations layer (`?layer=health`) drew only HRSA health centers. It becomes **Care locations**: one layer
(AGENTS.md, "One thing at a time"), clustered on the server, with each kind in its own colour and a legend that names
every kind drawn.

## Sources and kinds

| Kind | Source | Where in the warehouse | Served |
| --- | --- | --- | --- |
| `health_center` | HRSA Data Warehouse, health center sites | `care_location`, from `stg_hrsa__health_center_site` | yes: 18,129 placed sites |
| `hospital` | HIFLD hospitals | `care_location`, from `staging.stg_hifld__location` (`organization_type = 'hospital'`) | yes: 7,496 placed hospitals |
| `treatment` | SAMHSA FindTreatment.gov | `bronze.bronze_samhsa_treatment_facility` | **no**, not until #2588 records the terms check |

Until #2588, the layer draws two kinds and its legend names two. A kind with no rows isn't drawn or named (AGENTS.md,
"No colour without data").

## The model: `care_location`

`dbt_project/models/marts/care_location.sql` is published to `public` by `publish_public_serving`.

- **Grain.** One row per location with coordinates. A location we can't place isn't drawn or counted, and a health center
  whose location is withheld is left out.
- **Key.** PK `care_location_id` is `<source>:<source id>` (`hrsa:<site key>`, `hifld:<source_id>`). FK `jurisdiction_id`
  points to `jurisdictions`: the county whose Census boundary contains the point. Health centers are placed the same way
  in `homeless_resource`.
- **Columns.** `kind`, `name`, `address`, `city`, `state_code`, `state`, `zip`, `latitude`, `longitude`, `phone`,
  `website_url`, `source`, `source_url`, `source_updated_at`.
- **Tests.** Unique and not-null key, accepted values for `kind` and `source`, and `relationships` to `jurisdictions`.

## Refresh

1. HIFLD: `python -m ingestion.hifld.locations` lands the raw rows. HRSA: the health center site loader feeds
   `stg_hrsa__health_center_site`.
2. `dbt build --select care_location+` (the model and its tests), then `dbt run-operation publish_public_serving`.

Counts are from the local warehouse on 2026-12-18; every placed row has coordinates.

## The API

`GET /api/health/center-clusters?bbox=&zoom=&state=&kinds=` (`api/routes/health_center_points.py`) reads
`public.care_location`.

- **`kinds`** is a comma list of `health_center` and `hospital`. It defaults to `health_center`, so the map draws what it
  drew before until the UI asks for hospitals. An unknown kind is a 422, not an empty map.
- **Clusters are per kind.** Sites are grouped by kind and Web Mercator cell, so each entry in `clusters` has a `kind`,
  a count and a mean position, and a colour can follow the kind. Each entry in `points` has `kind` and `source`.
- **Credits.** The response's `kinds` lists the kinds read, in legend order, and `sources` gives each one's credit and
  link (HRSA for health centers, HIFLD for hospitals). `attribution` joins the credits of the kinds read.
- **Before `care_location` is published** (a server that hasn't run `publish_public_serving` since #3128), health
  centers are read from `homeless_resource` as before and `kinds` says `health_center` only. A hospitals-only request
  then answers `available: false`.
- `GET /api/health/center-states` still fits a state's map to its health centers.

## Still to do

- The UI: rename the layer Care locations, give each kind a colour from one palette constant the legend reads, and add a
  popup with the name, kind, address, phone, website and source credit. `?layer=health` keeps working.
- The SAMHSA kind, after #2588.
