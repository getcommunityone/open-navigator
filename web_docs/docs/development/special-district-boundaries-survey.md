---
title: Special district boundaries survey
sidebar_label: Special district boundaries survey
description: Survey of public government GIS boundary sources for the top eight special-district states (CA, IL, CO, FL, TX, WA, PA, NY) (#2928).
---

# Special district boundaries survey

Survey of public government GIS sources for special-district service polygons across the eight states with the most
tracked districts (CA, IL, CO, FL, TX, WA, PA, NY). Issue: [#2928](https://github.com/getcommunityone/open-navigator/issues/2928).
Checked 2026-12-19.

:::note
Government public-record sites only, fetched politely (`AGENTS.md`, Scraping). Where a portal's licence or bulk-fetch
terms were not directly read during this survey, that cell is marked **verify before bulk load** rather than assumed.
:::

## Summary by state

| State | Primary public source(s) | Coverage | Format / access | Licence / terms | Ready for loader? |
|---|---|---|---|---|---|
| **CO** | Colorado Department of Local Affairs (DOLA) via [Colorado Information Marketplace](https://data.colorado.gov/) and [Colorado Geospatial Portal](https://geodata.colorado.gov/) ([State Demography Office GIS](https://demography.dola.colorado.gov/)) | Statewide active special districts (metropolitan, water & sanitation, fire, park & rec, library, cemetery) | Direct download (GIS layers / shapefile) | Public state portal — **verify dataset licence & non-survey disclaimer before bulk load** | **Yes (first wave)** |
| **WA** | Washington State Department of Revenue (DOR): [Property Tax Data Downloads](https://dor.wa.gov/taxes-rates/property-tax/property-tax-data-downloads) and [Sales Tax GIS Data Downloads](https://dor.wa.gov/taxes-rates/retail-sales-tax/sales-tax-rate-changes/gis-data-downloads) (also [WA GeoPortal](https://geo.wa.gov/)) | Statewide property-tax districts (fire, library, EMS, flood, cemetery, airport, Tax Code Areas) and sales-tax districts | Direct ZIP shapefile download (annual property / quarterly sales) | Public state agency download — **verify terms before bulk load** | **Yes (first wave)** |
| **TX** | [TCEQ Water Districts Map Viewer](https://www.tceq.texas.gov/gis/water-districts-viewer) / [TCEQ GIS Data Hub](https://www.tceq.texas.gov/gis), [TWDB GIS Data](https://www.twdb.texas.gov/mapping/gisdata.asp), [TxGIO DataHub](https://data.geographic.texas.gov/) | Statewide water districts (MUDs, WCIDs, SUDs, PWS); county appraisal districts (e.g., HCAD, MCAD) carry fresher MUD shapefiles | Interactive viewer / GIS downloads; county CAD downloads | Public state/county agencies — **verify terms & direct shapefile availability before bulk load** | **Yes (first wave, water districts)** |
| **CA** | California State Board of Equalization (BOE) Tax Rate Areas (TRA) and county roll datasets; [California State Geoportal](https://gis.data.ca.gov/); county LAFCOs | Decentralized: county-level TRA polygons; statewide compilation reference via California Special Districts Association (CSDA) | County GIS / state geoportal layers | Public state/county portals — **verify LAFCO/BOE and CSDA terms before bulk load** | Partial (county-by-county or CSDA check) |
| **FL** | [Florida Geographic Data Library (FGDL)](https://fgdl.org/) (university-hosted clearinghouse, `.org`), [Florida Geospatial Open Data Portal](https://geodata.dep.state.fl.us/), and [FloridaCommerce Special Districts list](https://www.floridajobs.org) | Official non-spatial district list statewide; parcel-level `TAXAUTHCD` / `PUBLICLND` codes identify taxing districts | ESRI Shapefile / FGDB / GeoJSON parcels; CSV district directory | Public state/university clearinghouse — **verify FGDL redistribution terms per provider before bulk load** | Partial (requires dissolving parcels by tax code) |
| **IL** | Individual county GIS / County Clerk portals (e.g., Cook County Open Data, Lake County GIS); Illinois Dept. of Revenue (`REV.GIS.Tech@illinois.gov`) | Decentralized: no single statewide shapefile on `data.illinois.gov` | County GIS portals; IDOR boundary coordination | Public county/state agencies — **verify per county** | No (decentralized counties) |
| **PA** | [Pennsylvania Spatial Data Access (PASDA)](https://www.pasda.psu.edu/) (university-hosted clearinghouse, `.edu`) and [PA Open Data Portal](https://data.pa.gov/) plus county GIS offices | Decentralized: baseline municipalities, counties, and school districts statewide; authorities published per county/authority | PASDA downloads (provider-specific) | Public clearinghouse — **verify redistribution terms per provider** | No (decentralized counties/authorities) |
| **NY** | [NYS GIS Clearinghouse](https://gis.ny.gov/) / [NYS GIS Data Hub](https://gisdata.ny.gov/) (ITS & ORPTS tax parcels) plus county GIS portals (e.g., Westchester) | Baseline civil boundaries statewide; fire/water/lighting districts tied to county tax parcel benefit codes | Shapefile / FGDB / web services; county portals | Public state/county clearinghouse — **verify NYS ITS licence before bulk load** | Partial (county parcels or county GIS) |

## Recommended first three states for the loader

Issue [#2928](https://github.com/getcommunityone/open-navigator/issues/2928) asks for `python -m ingestion.special_districts.boundaries --state <XX>`
to cover at least the first three states. Based on this survey:

1. **CO (`DOLA`):** single statewide multi-category special-district inventory published directly through Colorado's state
   open-data portals. Note the state disclaimer that digitized legacy boundaries are informational, not survey-grade.
2. **WA (`DOR`):** clean annual ZIP shapefiles for property-tax districts (fire, library, EMS, flood, cemetery, airport,
   Tax Code Areas) plus quarterly sales-tax districts.
3. **TX (`TCEQ` / `TWDB` / `TxGIO`):** statewide water-district coverage (MUDs, WCIDs, SUDs), supplemented later by
   high-volume county appraisal districts where needed.

## Loader status

- **CO (`co_dola`):** `python -m ingestion.special_districts.boundaries --state CO [--apply]` downloads
  `https://storage.googleapis.com/co-publicdata/dlall.zip` (verified HTTP 200, ~16.1 MB, WGS84 shapefile, updated
  2026-12-07), keeps active polygons (`lgstatusid = 1`), drops all mailing-address fields, transforms geometries to
  EPSG `4269` `MultiPolygon`, and upserts into `bronze.bronze_special_district_boundary` (**3,772** active polygons
  loaded in local `dev`, all valid SRID `4269`).
- **TX (`tx_twdb_gcd`, `tx_twdb_ra_sld`):** `python -m ingestion.special_districts.boundaries --state TX [--apply]`
  downloads TWDB's [GCD_Shapefiles.zip](https://www.twdb.texas.gov/mapping/gisdata/doc/GCD_Shapefiles.zip)
  (**101** Groundwater Conservation Districts, last modified Dec 2019, `EPSG:4269`) and
  [RA_SLD_Shapefile.zip](https://www.twdb.texas.gov/mapping/gisdata/doc/RA_SLD_Shapefile.zip)
  (**38** active River Authorities and Special Law Districts, `STATUS = 'A'`, updated 2002–2009, `EPSG:4269`), and
  upserts all **139** valid SRID `4269` polygons into `bronze.bronze_special_district_boundary`. Normalized name
  match against 2,938 TX Census `gold.special_districts` rows: **79 / 101 (78.2%)** GCDs and **26 / 38 (68.4%)**
  RAs/SLDs (**105 / 139 = 75.5%** combined). Note: `gisweb.tceq.texas.gov/arcgis/rest/services/Public/WaterDistricts/MapServer`
  (covering MUDs/WCIDs/SUDs) returned HTTP 522 on 2026-12-19; retry later for fresher TX water-district coverage.
- **WA (`wa_dor`):** `python -m ingestion.special_districts.boundaries --state WA [--apply]` downloads 6 WA DOR Nov 2025
  property-tax shapefiles from `https://dor.wa.gov/sites/default/files/2025-11/` (`Fir2025.zip`, `Hsp2025.zip`,
  `Cem2025.zip`, `Pud2025.zip`, `Wat2025.zip`, `Prt2025.zip`, all `EPSG:2927` transformed to `EPSG:4269`). Because WA
  DOR leaves `DESCRIPTIO` blank and puts short codes in `DISTATTRIB`, the loader keeps only unambiguous pure
  county-numbered rows (`^/?\d+$`) with deterministic composite IDs (`<layer>:<county_num>:<num>`) and skips alpha-coded
  rows rather than guessing (and skips `Sew2025.zip` / `Lib2025.zip`, which have 7 and 1 pure-numeric rows). Loaded in
  local `dev`: **593** active polygons (`fir`: 337, `hsp`: 56, `cem`: 102, `pud`: 30, `wat`: 52, `prt`: 16), matching
  **447 / 593 (75.4%)** against 1,270 WA Census `gold.special_districts` rows (`258` fire, `46` hospital, `91`
  cemetery, `25` PUD, `21` water, `6` port).
- **dbt mart (`gold.special_district_boundary`):** local contracted table (not served; it holds the polygons), one row per
  `jurisdiction_id` (FK to `special_districts`), using the shared `norm_district_name` macro and source-priority scoping
  (`co_dola` = 1, `tx_twdb_gcd` = 1, `tx_twdb_ra_sld` = 2, `wa_dor` = 1) so overlapping datasets in the same state never
  turn a unique match into an ambiguous tie. Verified live in local `dev` (CO + TX, pre-WA rebuild): **2,654** rows
  (CO **2,549 / 3,157 = 80.7%**: `2,516` `exact_name_and_county`, `13` `exact_name_state_unique`, `20`
  `name_disambiguated_by_county`; TX GCD **79 / 101 = 78.2%**; TX RA/SLD **26 / 38 = 68.4%**).

## Next steps (tracked on #2928)

1. Confirm licence/terms and direct machine-readable download URLs for **CO**, **WA**, and **TX** before coding the
   first bulk pull.
2. Add `bronze.bronze_special_district_boundary` (`PK (source, source_feature_id)`, SRID `4269` `MultiPolygon`) and
   `python -m ingestion.special_districts.boundaries --state CO|WA|TX`.
3. Match loaded polygons to `special_districts.census_gov_id` by name and county, reporting the share matched per state.
4. Done 2026-12-23: matched `special_district_boundary` rows feed `zip_special_district_overlap`, a table of its own
   ([why](./zip-lookup-by-boundary.md#special-districts-by-boundary-2026-12-23-2928)).
