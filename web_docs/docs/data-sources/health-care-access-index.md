---
title: "County health care access index"
description: "How the county_health_care_access mart counts hospitals, health centers, dentists, mental health and addiction treatment facilities per 100,000 residents and ranks counties 0-100."
tags: [data-source, health, hifld, hrsa, samhsa, nppes, acs, county]
---

# County health care access index

The `county_health_care_access` mart answers "can people here get care?" for every U.S. county. One row per
county (`county_fips`, primary key; `county_jurisdiction_id` is a foreign key to `jurisdictions`). Issue
[#2549](https://github.com/getcommunityone/open-navigator/issues/2549).

## Sources

| Measure | Source | Bronze table | Refresh |
|---|---|---|---|
| `hospitals` | HIFLD Hospitals open layer (public U.S. government data, [hifld-geoplatform.hub.arcgis.com](https://hifld-geoplatform.hub.arcgis.com/)) | `bronze.bronze_locations` | `python -m ingestion.hifld.locations --file <parquet>` |
| `health_centers` | HRSA "Health Center Service Delivery and Look-Alike Sites" ([data.hrsa.gov](https://data.hrsa.gov/data/download)) | `bronze.bronze_hrsa_health_center_site` | `python -m ingestion.shelters.hrsa` |
| `mental_health_facilities`, `addiction_facilities` | SAMHSA [FindTreatment.gov](https://findtreatment.gov/) locator ([#2354](https://github.com/getcommunityone/open-navigator/issues/2354)) | `bronze.bronze_samhsa_treatment_facility` | `python -m ingestion.samhsa.treatment_facilities` |
| `dentists` | CMS NPPES monthly file ([download.cms.gov/nppes](https://download.cms.gov/nppes/NPI_Files.html)) | `bronze.bronze_nppes_dentist` | `python -m ingestion.nppes.dentists --zip <file>` |
| `population` | U.S. Census Bureau American Community Survey (ACS) 5-year, via `jurisdictions` | n/a | n/a |
| ZIP to county | HUD-USPS ZIP crosswalk ([hud-usps-crosswalk](./hud-usps-crosswalk.md)) | `bronze.bronze_jurisdictions_zip_county` | n/a |

Each bronze row keeps its source URL and fetched date.

### Terms and robots checks

- **SAMHSA.** findtreatment.gov/robots.txt allows all crawlers (`User-agent: *`, `Disallow:`). The loader reads the
  same JSON export the site's search results use, 500 facilities a page with 2 seconds between pages,
  identified as `open-navigator`. A 403 or 429 stops the run. The site's terms page is not served as text
  (it is a script-rendered page), so the check is recorded as robots.txt only; the owner should confirm the terms
  before a scheduled refresh. Facilities and organizations only.
- **CMS NPPES.** A public U.S. government file, free to download. The loader keeps active providers with a taxonomy
  code starting `1223` (dentists and dental specialists) and **only the practice-location address**, entity type,
  NPI, taxonomy codes and an organization's legal business name. It never keeps the mailing address, or the name of
  an individual provider. Raw zip is deleted after the bronze row count is verified.
- **HIFLD and HRSA.** Public U.S. government data, no personal data.

## Method

1. A facility counts in the county its source places it in. HIFLD and HRSA carry a county FIPS code. SAMHSA and
   NPPES carry a ZIP, which goes to the county with the largest share of that ZIP's addresses in the HUD crosswalk.
2. Rate per 100,000 residents = count / ACS population x 100,000.
3. Each rate becomes a percentile rank among counties with a rate for that measure (0 = lowest, 100 = highest).
4. `health_care_access_index` is the **mean of the available measures' percentile ranks**, 0 to 100.
   `measures_available` says how many of the five went in.
5. **Missing is not zero.** A source with no rows makes its measure `NULL` for every county and it leaves the
   index. A county with no ACS population has no rates. A county where a loaded source lists none has a real
   count of 0.
6. `sources_as_of` is the oldest of the sources' newest fetch dates.

The index measures how many facilities there are for the population, not their quality, price or whether they take
a given insurance. A county's patients often cross county lines; ZIP assignment is a single county per ZIP.

## API

`GET /api/health-care-access?state=<ST>` (`api/routes/health_care_access.py`) returns
`{available, state_code, counties: [...]}` reading `public.county_health_care_access`. Omitting `state` returns all
counties. Any measure whose source is unloaded stays `null` (never `0`), and `sources_as_of` is serialized as an ISO
date string. Before the mart is published, the route returns `{available: false, state_code, counties: []}`.

## Citations

- U.S. Department of Homeland Security, HIFLD Open Data, Hospitals.
- Health Resources and Services Administration, HRSA Data Warehouse, Health Center Service Delivery and Look-Alike Sites.
- Substance Abuse and Mental Health Services Administration, FindTreatment.gov Behavioral Health Treatment Services Locator.
- Centers for Medicare & Medicaid Services, National Plan and Provider Enumeration System (NPPES) data dissemination.
- U.S. Census Bureau, American Community Survey.
- U.S. Department of Housing and Urban Development, HUD USPS ZIP Code Crosswalk Files.
