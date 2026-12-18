---
sidebar_position: 62
title: Hospitals from CMS
description: The hospital mart, one row per Medicare-certified hospital from CMS Care Compare, its links to map points and counties, and how to refresh it.
---

# Hospitals from CMS

**Issue:** [#2623](https://github.com/getcommunityone/open-navigator/issues/2623) (first slice: the hospitals;
departments inside them come later)

The owner asked (2026-12-08) to help readers find where an office is inside a big hospital. That needs the hospitals
first, keyed the way every other hospital file is keyed: by the **CMS certification number (CCN)**.

## Source

CMS Care Compare, **Hospital General Information**, Provider Data Catalog dataset `xubh-q36u`
(https://data.cms.gov/provider-data/dataset/xubh-q36u). Checked in the catalog on 2026-12-18: access level public,
modified 2026-10-26, 5,435 hospitals. A U.S. government work, public domain; CMS refreshes it quarterly.

## Load and build

```bash
python -m ingestion.cms.hospitals --download            # or --file <csv> --release-date <date>
dbt build --select stg_cms__hospital_general hospital hospital_ed_time
dbt run-operation publish_public_serving
```

- **Bronze** `bronze.bronze_cms_hospital_general`: one row per CCN (PK `facility_id`), every column as published
  (text), plus the parsed `emergency_services` flag. A newer file replaces a hospital's row. The CMS star rating is kept
  here and not served.
- **Staging** `stg_cms__hospital_general`: trimmed, blanks to null, the 5-digit ZIP.
- **Mart** `hospital` (gold, published to `public`; contract `dbt_project/contracts/hospital.odcs.yaml`): one row per
  hospital, PK `ccn`. Columns: `hospital_name`, `address`, `city`, `state_code`, `state`, `zip_code`, `county_name`,
  `jurisdiction_id`, `county_from`, `phone`, `hospital_type`, `ownership`, `emergency_services`, `care_location_id`,
  `dataset_id`, `release_date`, `source_url`, `fetched_at`.

## Links

- **`care_location_id`** (FK → `care_location`): the Care Locations map's hospital point (HIFLD), matched as
  `hospital_ed_time` matches it: same state and 5-digit ZIP, and the same normalized street address or name. Kept only
  when exactly one point matches and that point matches no other hospital; otherwise null, never guessed.
- **`jurisdiction_id`** (FK → `jurisdictions`): the county. From the matched point's county (the Census boundary that
  contains it), else the county holding most of the ZIP code's residents in the HUD ZIP-county crosswalk.
  `county_from` says `point` or `zip`.
- **`hospital_ed_time.ccn`** is now a foreign key to `hospital.ccn`: every hospital with an ER figure is in the file.

## Counts (local warehouse, 2026-12-18)

| | Hospitals |
| --- | --- |
| In the file | 5,435 |
| Linked to a map point | 4,140 (76%) |
| With a county | 5,417 (4,135 from the point, 1,282 from the ZIP) |
| No county | 18 (6 in territories; 12 with a ZIP the crosswalk doesn't place) |
| With emergency services | 4,501 |

By type: acute care 3,094, critical access 1,386, psychiatric 632, VA 132, children's 94, rural emergency 49,
Department of Defense 32, cancer 11, long-term 5.

## Not yet

- No API route or page reads `hospital` yet, so it is not synced to the hosted databases (`NON_SERVING` in
  `sync_public_to_neon.py`).
- Departments and clinics inside a hospital (NPPES, `hospital_department`, with `where_inside`) are the next slice.
