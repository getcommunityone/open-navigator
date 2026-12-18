---
title: MTAS city directory (Tennessee)
description: Every Tennessee city's city hall address, office hours, population, county and grand division, from the University of Tennessee MTAS export.
sidebar_label: MTAS city directory (TN)
---

# MTAS city directory (Tennessee)

Owner issue: [#2748](https://github.com/getcommunityone/open-navigator/issues/2748).

The University of Tennessee's Municipal Technical Advisory Service (MTAS) publishes a directory of all of Tennessee's
cities and towns as one CSV export:

- **Source:** `https://www.mtas.tennessee.edu/mtas_api/v1/csv/city` (345 rows on 2026-12-09).
- **Columns:** `City`, `Address`, `Zip`, `Office Hours`, `Population` (certified), `County`, `Grand Division`.
- **Credit:** "University of Tennessee Municipal Technical Advisory Service (MTAS)". MTAS notes that it doesn't verify
  what municipalities send, so the address and office hours are shown as MTAS lists them, with that note.

We didn't hold city hall addresses or office hours for Tennessee places before this.

## Loading it

`python -m ingestion.mtas.cities` reads the copy cached at `data/cache/state_directories/TN/saved/mtas-cities.csv`
(fetched once with the open-navigator user agent). It lands every row in `bronze.bronze_mtas_city`:

| Column | Type | Notes |
| --- | --- | --- |
| `city` | text | PK, the name as MTAS publishes it |
| `address` | text | city hall street address |
| `zip` | text | kept as text; a dropped leading zero is restored |
| `office_hours` | text | as published |
| `population` | integer | certified population |
| `county` | text | |
| `grand_division` | text | East, Middle or West |
| `source_url` | text | the export URL |
| `fetched_at` | timestamptz | when the export was fetched |

- `--fetch` makes one request for the export with the open-navigator user agent and refreshes the cached copy. A 403
  or 429 stops the loader.
- `--dry-run` parses and reports without writing.
- If MTAS changes the export's columns, the loader refuses to load.

## Matching to our jurisdictions

`stg_mtas__city` (staging view) types the bronze rows and adds a name and county match key
(`normalize_jurisdiction_label_for_match`: lower case, "St." as "Saint", a leading "City of" or trailing "town" or
"county" dropped). Until the first load creates `bronze.bronze_mtas_city` it reads an empty stand-in, so a build never
fails.

`jurisdiction_office` (marts, `public`) has one row per jurisdiction: `jurisdiction_id` (PK, FK to `jurisdictions`),
`state_code`, `state`, `office_address`, `office_zip`, `office_hours`, `source` (`mtas`), `source_url`,
`source_fetched_at`, `source_name` (the place as MTAS writes it) and `match_basis`. Each MTAS row is matched to a
Tennessee city row of `jurisdictions` on the name key:

1. one candidate: that one (`name`);
2. several, of which exactly one is a government: the government (`name_government`);
3. several, of which exactly one is in MTAS's county (from `jurisdiction_county_crosswalk`): that one (`name_county`).

Anything still ambiguous, every unmatched row, and a jurisdiction two MTAS rows match are left out, never guessed. A
dbt unit test covers each rule and each way a row is left out.

## Still to do

- Run the load on the local warehouse, then the dbt rebuild (the owner's step).
- The match rate (`select count(*) from jurisdiction_office` against MTAS's 345 rows), recorded here, with the
  unmatched names.
