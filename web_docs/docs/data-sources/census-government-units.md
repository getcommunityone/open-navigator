---
title: Census list of every US government
description: "The Census 2022 Government Units list: all 92,150 governments, including 39,555 special districts, and how it is loaded."
---

# Census list of every US government

The Census Bureau's 2022 Census of Governments publishes a list of every government in the country: states, counties,
cities, towns and townships, school districts and special districts. We load it so the site can include special
districts (fire, water, housing, libraries, parks, transit and others), which no other source we read covers, and so
every government gets the website the Census lists for it (#2870).

## Source

- File: [govt_units_2022.ZIP](https://www2.census.gov/programs-surveys/gus/datasets/2022/govt_units_2022.ZIP), one
  Excel workbook and a documentation PDF. Public domain, no key.
- Each row is a government: its Census id, name, mailing address, the title of the office that answered the survey
  (no person's name), website, FIPS codes and, by sheet, population, function or school enrollment.

| Sheet | `sheet` value | Governments | With a website |
|---|---|---:|---:|
| General Purpose (states, counties, municipalities, townships) | `general_purpose` | 38,736 | 16,174 |
| Special District | `special_district` | 39,555 | 11,278 |
| School District | `school_district` | 12,546 | 11,730 |
| DEP School Dist (school systems run by another government) | `dependent_school_district` | 1,313 | 854 |

## Load

```bash
python -m ingestion.census.government_units            # downloads once to data/cache/census_gov_units/2022/
python -m ingestion.census.government_units --dry-run  # read and count only
```

The workbook is read with the standard library (no new dependency) and upserted into
`bronze.bronze_census_government_unit`, one row per government, primary key `census_gov_id`.

- `census_gov_id` is the 14-digit Census government id. Thirty-six special districts, mostly new in 2022, have only the
  6-digit id; they are keyed `pid6_<id>`.
- Values are kept as the file gives them, as text, except `is_active` (boolean) and `source_year` (integer). Typing,
  the match to our jurisdictions and the website ranking are done in dbt (#2872).

## Special districts in dbt (#2872)

- `staging.stg_census__government_unit` types the columns, splits function codes from names, and cleans websites.
- `gold.special_districts`: one row per active special district (39,313; 10,361 tracked, see [Which special districts we track](../development/special-districts-tracking.md)), PK
  `jurisdiction_id = 'special_district_' || census_gov_id`, with `district_function_code` and `district_function`,
  `state_code`, and `county_jurisdiction_id`, an FK to `jurisdictions` for the county of the mailing address (not the
  whole service area). 10,605 have their own website. It isn't published to `public` yet (#2873), and the districts
  join `jurisdictions` after a name-matcher audit (#2880).

| Function | Districts | With a website |
|---|---:|---:|
| Local fire protection | 5,952 | 1,380 |
| Other multi-function | 5,091 | 947 |
| Water supply | 3,534 | 689 |
| Housing and community development | 3,298 | 945 |
| Soil and water conservation | 2,536 | 976 |
| Drainage | 2,394 | 83 |
| Sewerage | 1,821 | 406 |
| Cemeteries | 1,673 | 71 |
| Libraries | 1,668 | 1,336 |
| Parks and recreation | 1,451 | 637 |

## On the site: the Special Districts filter (#2873)

`public.special_districts` is published for the Places page (`/jurisdictions`):

- Choosing the **Special Districts** level (URL `levels=special_district`) lists districts with the places, tracked
  districts first. A **What the district does** picker appears (URL `function=<Census code>`, e.g. `function=24`
  for fire), and the scope line under the result count names the chosen function.
- Each district tile shows its function and county, and links its own website. Districts have no page of their own
  until they join `jurisdictions` (#2880).
- API: `GET /api/search?types=jurisdictions&jurisdiction_levels=special_district&district_function=24`, and
  `GET /api/search/special-district-functions?state=CO` for the picker (code, name, districts, tracked, all
  counted from `public.special_districts`).

## What comes next

The [special districts epic](https://github.com/getcommunityone/open-navigator/issues/2870) uses this table to add
special districts as a jurisdiction type (#2872), a filter (#2873), a rule for which districts we track (#2874), and
their meetings (#2875), decisions (#2876) and boards (#2877).
