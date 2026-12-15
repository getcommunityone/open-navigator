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

## Still to do

- Run the load on the local warehouse.
- The dbt model (`jurisdiction_office`, one row per jurisdiction, PK and FK `jurisdiction_id`). It matches each row to
  its Tennessee `jurisdictions` row by name and state, breaks ties by county, keeps unmatched rows out, and has tests.
- The match rate, recorded here.
