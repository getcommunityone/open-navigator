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
- `GET /api/health/center-states` gives each state's `centers` and `hospitals` with their bounds, and the totals
  `total` (health centers) and `hospitals_total`. Before `care_location` is published, `hospitals` is 0.

## The map (2026-12-18)

The Access to health care story's locations layer is named **Care locations** (the URL stays `?layer=health`).

- **Two kinds, each its own mark.** Health centers are round and grey (`HEALTH_COLOR`, the locations ink); hospitals are
  square and dark magenta (`HOSPITAL_COLOR`, 6.3:1 on white). Both constants live in
  `web_app/src/components/stance/healthColor.ts`, and the legend reads them through `POINT_LAYERS.health`
  (`pointLayers.ts`). The key names a kind only when the map draws one.
- **Counts.** A state's circle on the national map counts both kinds, and the line over the map says, for example,
  "217 health centers and 131 hospitals in Alabama." A kind with none is left out of the words. The ⓘ says what is and
  isn't counted (other clinics, urgent care and treatment centers aren't).
- **Street map** (`HealthClusterMap.tsx`). Both kinds, merged each on its own, so a number never mixes kinds. A pin's
  popup gives the name, the kind, the address, phone and website as the source has them.
- **Hospital ER times (#3136).** A hospital that CMS reports an OP-18b figure for shows, in this order: "In an
  emergency, call 911. Don't choose an ER by wait time.", then "Typical ER visit: N minutes (median, Jan–Dec 2025)" with
  an ⓘ saying it is the median time patients spent in the emergency department before going home, over a past period,
  not a live wait, and a link to CMS Care Compare. A hospital without a figure (or with a missing period) says nothing
  about the ER, never 0. The figures come from the API once #4547 is served; until then no hospital shows one.
- **Credits** under the map: HRSA for health centers and HIFLD for hospitals, each with its link.

## Still to do

- The SAMHSA kind, after #2588.
