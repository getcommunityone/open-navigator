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

## What comes next

The [special districts epic](https://github.com/getcommunityone/open-navigator/issues/2870) uses this table to add
special districts as a jurisdiction type (#2872), a filter (#2873), a rule for which districts we track (#2874), and
their meetings (#2875), decisions (#2876) and boards (#2877).
