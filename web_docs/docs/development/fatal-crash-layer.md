---
title: Deadly crashes layer
description: The Traffic safety map's "Deadly crashes" locations layer, from NHTSA's Fatality Analysis Reporting System (FARS), and what it leaves out.
sidebar_label: Deadly crashes layer
---

# Deadly crashes layer

Owner issue: [#4022](https://github.com/getcommunityone/open-navigator/issues/4022) (story MAP-5.1). The owner,
2026-12-15, on the Traffic safety map for Georgia: "we should show location of deadly accidents here."

## Source

NHTSA's **Fatality Analysis Reporting System (FARS)** publishes one national file a year of every crash on a public road
in which someone died: `https://static.nhtsa.gov/nhtsa/downloads/FARS/<year>/National/FARS<year>NationalCSV.zip`
(about 33 MB a year zipped). It is public U.S. government data. Credit wherever the dots show: "NHTSA, Fatality
Analysis Reporting System", linked to the source.

- **Years:** the five latest published, 2020 to 2024 today. 2025 isn't published yet.
- **Finality:** the newest year (2024) is NHTSA's Annual Report File, which can change when the final file comes out.
  The loader marks it `is_final = false` (years after `--final-through`, default 2023).
- **Date loaded:** not loaded yet. The first run (owner's machine) records its date here.

## What is loaded, and what never is

Only the crash-level file, `accident.csv`, is read: one row per crash. The person, vehicle and other files (age, sex,
race, alcohol and drug results, injuries, hospital times) are never opened, so none of it can reach bronze or the site.
Bronze keeps the crash row whole, as the source gives it. What is served is decided in dbt: the site never shows the
exact day or hour, or any detail that would point to one person, and never links a crash to a news story or an
obituary (AGENTS.md, Privacy and data ethics).

## Built so far

- **Loader** (16 Dec 2026, cloud worker 4): `python -m ingestion.fars.load --years 2020-2024`
  (`packages/ingestion/src/ingestion/fars/load.py`). One download per year from the `.gov` host, identified as
  `open-navigator`; a 403 or 429 stops the run. It reads `accident.csv` from the year's zip (wherever it sits, any
  case), checks the columns it needs (`ST_CASE`, `STATE`, `COUNTY`, `MONTH`, `FATALS`, `LATITUDE`, `LONGITUD`), and
  upserts `bronze.bronze_fars_accident`: one row per crash, primary key `(crash_year, st_case)`, with `is_final`,
  `source_url`, `file_sha256`, the raw `record` (JSONB) and `loaded_at`. `--dry-run` writes nothing; `--no-download`
  loads the cached zips in `data/cache/fars/`. A year far shorter than its last load is refused (`--force` to load it).
  Nothing is deleted: a case a corrected file drops keeps its older `loaded_at`, and staging keeps each year's latest
  load only. Tests: `packages/ingestion/tests/test_fars_load_4022.py` (zips built in memory, no network).

## Still to do

- The first load (owner's machine): `python -m ingestion.fars.load --years 2020-2024`, then the date above.
- Staging and the mart `fatal_crash` (contract in #4022): coordinates FARS marks unknown (latitude 77.7777, 88.8888,
  99.9999 and their longitude twins) become null and the crash is not drawn; a test checks every served row lies in
  its state's bounds.
- `GET /api/traffic-safety/crashes?state=&bbox=&zoom=`, grouped on the server; the "Deadly crashes" choice in the
  Compare menu (`?layer=crashes`), on Traffic safety only.

## What the layer leaves out

Crashes with no coordinates (Arizona 54 and New York 48 in 2024 had the most), crashes where nobody died, and the
fact that 2024 isn't final. These go behind the ⓘ. The counts make no rising or falling claim without a rate behind
them (CLAUDE.md, Trends Are Shares).
