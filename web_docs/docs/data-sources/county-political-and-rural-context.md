---
title: County political and rural context
description: The two county files behind the red vs blue and rural vs urban splits of data center comments (#1260), how they are loaded, and the split counts.
---

# County political and rural context (#1260)

Epic #1232 splits data center comments by red vs blue counties (the 2024 presidential margin, "heavily" at 15 points or
more) and by rural vs urban counties. Neither file was in the warehouse. These two loaders land them in bronze as
published; the split itself is built in dbt.

## County presidential returns

- **Source:** MIT Election Data and Science Lab, "County Presidential Election Returns 2000-2024", Harvard Dataverse
  ([doi:10.7910/DVN/VOQCHQ](https://doi.org/10.7910/DVN/VOQCHQ)). One CSV with one row per county, candidate and vote
  mode: `year, state, state_po, county_name, county_fips, office, candidate, party, candidatevotes, totalvotes,
  version, mode`.
- **License:** [CC0 1.0 Universal Public Domain Dedication](https://creativecommons.org/publicdomain/zero/1.0/).
  Harvard Dataverse's Community Norms ask for credit by citation, so we use the citation on the dataset page (version 20,
  checked 2026-12-16):

  > MIT Election Data and Science Lab, 2018, "County Presidential Election Returns 2000-2024",
  > https://doi.org/10.7910/DVN/VOQCHQ, Harvard Dataverse, V20, UNF:6:xvsJJxrfXMIvzAuDYlfvVw== [fileUNF]

  `county_political_context.election_citation` carries it, and any page, chart or API response that shows the vote
  columns shows it. When a newer version of the file is loaded, update the citation in the model and here.
- **Loader:** `python -m ingestion.elections.county_president [--years 2024] [--csv <file>] [--dry-run]` reads the
  copy a person downloaded to `data/cache/elections/countypres_2000-2024.csv`.
- **Bronze:** `bronze.bronze_mit_county_president`, one row per source row of the chosen years, with `source_url` and
  `source_file`. `county_fips` is 5-digit text (`1001` becomes `01001`); `NA` or a non-county code is null, never
  guessed. A year is replaced whole on a re-run.
- **Vote modes:** some states report by mode (ELECTION DAY, EARLY, ABSENTEE, PROVISIONAL) instead of `TOTAL`. Bronze
  keeps every row; staging sums the modes per county and candidate, and uses `TOTAL` where a state gives it.

## Rural-Urban Continuum Codes 2023

- **Source:** USDA Economic Research Service,
  [Rural-Urban Continuum Codes](https://www.ers.usda.gov/data-products/rural-urban-continuum-codes), 2023 edition.
  One code per county, 1 (metro, 1 million people or more) to 9 (nonmetro, under 5,000 urban people, not adjacent to a
  metro area), with the 2020 population and a description.
- **Loader:** `python -m ingestion.usda.rucc [--csv <file>] [--dry-run]` reads the copy downloaded to
  `data/cache/usda/Ruralurbancontinuumcodes2023.csv`. It reads either ERS layout: long (`FIPS, State, County_Name,
  Attribute, Value`) or wide (`FIPS, State, County_Name, Population_2020, RUCC_2023, Description`). Any other layout
  stops the load. UTF-8 or Latin-1.
- **Bronze:** `bronze.bronze_usda_rucc`, PK `county_fips`, with `population_2020`, `rucc_2023` (a code outside 1 to 9
  is null), `description`, `source_url` and `source_file`.

Tests: `packages/ingestion/tests/test_county_context_loaders_1260.py`.

## Staging and the county mart

- `stg_mit__county_president`: one row per year, county FIPS, candidate and party. `year` is an integer. Where a county
  and candidate have a `TOTAL` row it is used; otherwise the vote modes are summed. Rows without a 5-digit county FIPS
  are dropped, and so are summary rows with no party (`TOTAL VOTES CAST`, `UNDERVOTES`), which would count votes twice.
  `party_group` is `DEMOCRAT`, `REPUBLICAN` or `OTHER`. Three kinds of codes are put right (checked in version 20):
  - **Alaska** reports by state house district, and three district codes are also borough codes (02020 is District 20 and
    Anchorage). Every district row is dropped, so Alaska has no county results.
  - **Kansas City, Missouri** is reported apart from the rest of Jackson County, so its votes are added to Jackson County.
  - **Oglala Lakota County, South Dakota** gets its current code, 46102 (the file has 46113).
- `stg_usda__rucc`: one row per county FIPS, `rucc_2023` as an integer, and `rural_urban`: `urban` for codes 1 to 3
  (metro) and `rural` for 4 to 9 (nonmetro).
- `county_political_context`: one row per county FIPS that matches a county in `jurisdictions`. Its primary key is
  `county_fips`, and `jurisdiction_id` is a unique foreign key to `jurisdictions`.
  - Columns: `state_code`, `state`, `total_votes_2024`, `dem_share`, `rep_share` (0 to 1, of all presidential votes
    in the county), `margin_pts` and `rucc_2023`, `rural_urban`, with both source URLs and `election_citation`.
  - `margin_pts` is (`rep_share` − `dem_share`) × 100, so a positive number is a Republican lead. "Heavily" red or blue
    is 15 points or more either way (epic #1232).
  - A county with a result but no code, or a code but no result, keeps the missing columns null.
- `data_center_comment.county_fips` is the foreign key from a comment to this table. A county's or town's comment takes the
  county in its own Census code, and a city's takes the county its centre is in (`jurisdiction_county_crosswalk`).

## The splits

Local warehouse, 24 December 2026. 2,085 of the 2,601 data center comments have a county. The other 516, from 105
recordings, have no matched government yet.

| 2024 presidential result in the county | Counties | Recordings | Comments |
|---|---:|---:|---:|
| Republican lead of 15 points or more | 69 | 182 | 789 |
| Republican lead under 15 points | 21 | 64 | 284 |
| Democratic lead under 15 points | 20 | 55 | 549 |
| Democratic lead of 15 points or more | 32 | 87 | 459 |
| No result (Connecticut) | 3 | 4 | 4 |

| USDA code | Counties | Recordings | Comments |
|---|---:|---:|---:|
| Urban (1 to 3) | 118 | 336 | 1,880 |
| Rural (4 to 9) | 27 | 56 | 205 |

These are sizes, not a finding. They follow where we hold recordings with timed captions, so they don't show that one kind of
county talks about data centers more than another. A comparison needs the share of recorded meetings
([trend measures](../development/trend-measures.md)).

## Not covered

- Connecticut's results are by its eight old counties, and `jurisdictions` holds its nine planning regions, so
  Connecticut has no results here until the two are matched.
