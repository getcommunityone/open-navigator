---
title: Parcel boundaries and small parcel maps
description: How we get parcel boundaries for free, county by county, process them on a laptop, and publish only small, cleared maps of specific places such as data center sites.
---

# Parcel boundaries and small parcel maps

Issue: [#2612](https://github.com/getcommunityone/open-navigator/issues/2612). Owner's decision, 8 December 2026.

## In short

- There is no free nationwide parcel layer. Regrid's free Esri map shows boundaries, but the data behind it is sold,
  and its terms cover the free layer too. We don't copy it.
- We collect parcels ourselves from each state or county that publishes them, **process them on a laptop**, and keep
  only the **places we need** (data center sites first). Nothing whole-state goes into Neon or Databricks.
- A public map keeps three fields (`parcel_id`, `situs_address`, `acreage`) and is built only from sources whose terms
  we have read and recorded as allowing republishing.

<details>
<summary>The steps, with commands</summary>

1. **Find a source.** `python -m scrapers.parcels.sources --county-only` lists the states without a full statewide
   layer. Where a state has one, use its URL from `seeds/state_parcel_sources.csv`. Otherwise use a county endpoint
   (OpenAddresses, the ArcGIS Hub scout, or `seeds/<st>_manual_overrides.json`).
2. **Download boundaries near the places you care about.**

   ```bash
   python -m scrapers.parcels.geometry --url <county layer> \
     --points-csv <sites.csv with latitude,longitude> --radius-m 1000 \
     -o data/cache/parcels/geometry/<name>.geojson \
     --license-url <the county's terms page> --republish-allowed unknown
   ```

   It asks only for parcels inside a box around each site, in WGS84, identifies as `open-navigator`, and stops on a
   403 or 429. It writes `<name>.geojson.source.json` beside the file: the endpoint, when it was fetched, the boxes,
   and the licence fields. The attribute harvester (`extract_parcel_attributes`, no geometry) follows the same rules:
   it identifies as `open-navigator` and a 403 or 429 stops it with `SourceRefusedError`, with no retry
   ([#2615](https://github.com/getcommunityone/open-navigator/issues/2615)).
3. **Record the licence.** Read the source's terms. If they allow republishing, re-run step 2 with
   `--republish-allowed yes`. "Unknown" is the default and blocks publishing.
4. **Build the map file.**

   ```bash
   python -m scrapers.parcels.tiles data/cache/parcels/geometry/<name>.geojson \
     -o data/cache/parcels/tiles/<name>.pmtiles --public
   ```

   This needs [tippecanoe](https://github.com/felt/tippecanoe) 2.17 or later. `--public` refuses any input not cleared
   in step 3, and strips every field except the three public ones.
5. **Host it cheaply.** A PMTiles file is one static file that a free viewer (MapLibre) reads directly, with no server
   or database. It can also be uploaded to ArcGIS Online.

</details>

<details>
<summary>Which states publish a whole-state layer</summary>

`packages/scrapers/src/scrapers/parcels/seeds/state_parcel_sources.csv` has one row per state plus DC. The status
comes from the NSGIC 2025 Geospatial Maturity Assessment as summarised by
[MMCG Analytics](https://mmcganalytics.com/articles/state-of-us-parcel-records/) (July 2026). Four rows the summary
leaves out (Arizona, Colorado, DC, Pennsylvania) are `unknown`, with a URL from a
[2023 community list](https://revolutionarygis.wordpress.com/2023/01/31/state-wide-parcel-data-dumps/).

On 8 December 2026 the file has 20 states at `yes`, 7 `partial`, 20 `no` and 4 `unknown`. The URLs were copied from
those two pages and not opened from this session. Every licence column is `unknown` until someone reads that state's
terms. "Public" in the survey does not always mean free or republishable.

</details>

<details>
<summary>Alabama: counties with no known parcel endpoint</summary>

`python -m scrapers.parcels.gaps --state AL` writes `data/cache/parcels/al/_missing_counties.csv` from the local
OpenAddresses checkout, the manual overrides and the Census gazetteer.

From the OpenAddresses `sources/us/al` folder on 8 December 2026: 34 county files list a parcel layer, plus Tuscaloosa
from our manual override, so 35 of Alabama's 67 counties are covered. The other 32 have no known county endpoint:

Barbour, Bibb, Butler, Chambers, Chilton, Choctaw, Clarke, Clay, Coffee, Conecuh, Covington, Crenshaw, Dale, Escambia,
Fayette, Geneva, Greene, Henry, Lamar, Lee, Lowndes, Madison, Marengo, Marion, Mobile, Perry, Pickens, Randolph,
Tallapoosa, Walker, Washington, Winston.

Three of those have a city layer in OpenAddresses that covers part of the county: Lee (Auburn), Madison (Huntsville)
and Mobile (Mobile). For the rest, the next step is a public-records request to the county's revenue commissioner or
tax assessor. The `request_status` column in the gaps file tracks it. Contacting officials is done by the owner, at
their official address (AGENTS.md, "Contact").

</details>

<details>
<summary>Publishing to ArcGIS Online, and what we may publish (#2854)</summary>

The goal (Q1 2027) is a free, open parcel layer on ArcGIS Online: as much of the country as our sources' licences
allow us to republish. The owner applies to Esri's Nonprofit Program for the storage this needs (tracked in #2859);
its terms go here once granted.

**Dry run first.** `python -m scrapers.parcels.arcgis --input <cleared .geojson> --item-title <title> --dry-run`
checks a file without uploading it:

- the same licence gate as `tiles --public`: the file's `.source.json` must say `republish_allowed: yes`;
- the published fields are only `parcel_id`, `situs_address` and `acreage`, plus `source` and `fetched_at` from the
  sidecar. Owner names and values never leave the machine;
- the item description credits the source and its licence with a link back, and says the data isn't from Regrid.

A run without `--dry-run` stops (exit code 2): the upload itself waits on the nonprofit program and on the owner's yes
before any publish that spends ArcGIS credits, with credit usage read before and after.

**Coverage.** `packages/scrapers/src/scrapers/parcels/seeds/parcel_publish_status.csv` has one row per state (and per
county once county layers are cleared), keyed by `state_code` and `county_fips` (blank for statewide). Its statewide
rows are generated from `state_parcel_sources.csv`; `arcgis_item_id`, `published_at` and a hand-written
`blocked_reason` are kept when it is regenerated. A test fails when the seed or the table below is out of date. To
refresh both: `python -m scrapers.parcels.coverage --write --doc`.

{/* parcel-coverage:start */}

51 rows: 0 published on ArcGIS Online; republishing allowed 0, not allowed 0, not checked 51. Generated from `seeds/parcel_publish_status.csv` by `python -m scrapers.parcels.coverage --write --doc`.

| State | County | Source | Licence | Republish | Published | Blocked because |
|---|---|---|---|---|---|---|
| Alaska (AK) | statewide | [layer](https://gis.data.alaska.gov/datasets/458be3d8aafa47cd882af05cee983f6b_0/explore) | — | unknown | no | no statewide layer; county by county |
| Alabama (AL) | statewide | — | — | unknown | no | no statewide layer; county by county |
| Arkansas (AR) | statewide | [layer](https://geodata.gis.arkansas.gov/) | — | unknown | no | licence not checked yet |
| Arizona (AZ) | statewide | — | — | unknown | no | no statewide layer; county by county |
| California (CA) | statewide | — | — | unknown | no | no statewide layer; county by county |
| Colorado (CO) | statewide | [layer](https://geodata.colorado.gov/datasets/COOIT::colorado-public-parcels/about) | — | unknown | no | licence not checked yet |
| Connecticut (CT) | statewide | [layer](https://geodata.ct.gov/datasets/ctmaps::connecticut-cama-and-parcel-layer/about) | — | unknown | no | licence not checked yet |
| District of Columbia (DC) | statewide | [layer](https://opendata.dc.gov/pages/lots-in-dc) | — | unknown | no | licence not checked yet |
| Delaware (DE) | statewide | [layer](https://de-firstmap-delaware.hub.arcgis.com/maps/35154346e73748ef915d863651839ccc/about) | — | unknown | no | licence not checked yet |
| Florida (FL) | statewide | [layer](https://geodata.floridagio.gov/datasets/FGIO::florida-statewide-parcels/about) | — | unknown | no | licence not checked yet |
| Georgia (GA) | statewide | — | — | unknown | no | no statewide layer; county by county |
| Hawaii (HI) | statewide | [layer](https://planning.hawaii.gov/gis/download-gis-data-expanded/) | — | unknown | no | licence not checked yet |
| Iowa (IA) | statewide | — | — | unknown | no | no statewide layer; county by county |
| Idaho (ID) | statewide | [layer](https://the-idaho-map-open-data-idaho.hub.arcgis.com/datasets/parcels-public) | — | unknown | no | licence not checked yet |
| Illinois (IL) | statewide | — | — | unknown | no | no statewide layer; county by county |
| Indiana (IN) | statewide | [layer](https://www.indianamap.org/datasets/INMap::parcel-boundaries-of-indiana-current/about) | — | unknown | no | licence not checked yet |
| Kansas (KS) | statewide | — | — | unknown | no | no statewide layer; county by county |
| Kentucky (KY) | statewide | — | — | unknown | no | no statewide layer; county by county |
| Louisiana (LA) | statewide | — | — | unknown | no | no statewide layer; county by county |
| Massachusetts (MA) | statewide | [layer](https://www.mass.gov/info-details/massgis-data-property-tax-parcels) | — | unknown | no | licence not checked yet |
| Maryland (MD) | statewide | [layer](https://planning.maryland.gov/Pages/OurProducts/downloadFiles.aspx) | — | unknown | no | licence not checked yet |
| Maine (ME) | statewide | [layer](https://www.maine.gov/geolib/catalog.html#planning) | — | unknown | no | no statewide layer; county by county |
| Michigan (MI) | statewide | [layer](https://www.michigan.gov/dtmb/services/maps/mgf-data-hub/boundaries-and-mgf/tax-parcels) | — | unknown | no | licence not checked yet |
| Minnesota (MN) | statewide | [layer](https://gisdata.mn.gov/dataset/plan-parcels-open) | — | unknown | no | licence not checked yet |
| Missouri (MO) | statewide | — | — | unknown | no | no statewide layer; county by county |
| Mississippi (MS) | statewide | [layer](https://maris.mississippi.edu/HTML/DATA/data_Cadastral/CadastralFramework.html) | — | unknown | no | licence not checked yet |
| Montana (MT) | statewide | [layer](https://msl.mt.gov/geoinfo/msdi/cadastral/) | — | unknown | no | licence not checked yet |
| North Carolina (NC) | statewide | [layer](https://www.nconemap.gov/pages/parcels) | — | unknown | no | licence not checked yet |
| North Dakota (ND) | statewide | [layer](https://gishubdata-ndgov.hub.arcgis.com/maps/ac6da1176038457db16e8debe3f1abaf/about) | — | unknown | no | licence not checked yet |
| Nebraska (NE) | statewide | — | — | unknown | no | no statewide layer; county by county |
| New Hampshire (NH) | statewide | [layer](https://www.nhgeodata.unh.edu/datasets/NHGRANIT::nh-parcel-mosaic-polygons/explore) | — | unknown | no | no statewide layer; county by county |
| New Jersey (NJ) | statewide | [layer](https://nj.gov/njgin/edata/parcels/) | — | unknown | no | licence not checked yet |
| New Mexico (NM) | statewide | — | — | unknown | no | no statewide layer; county by county |
| Nevada (NV) | statewide | — | — | unknown | no | no statewide layer; county by county |
| New York (NY) | statewide | [layer](https://gis.ny.gov/parcels) | — | unknown | no | licence not checked yet |
| Ohio (OH) | statewide | [layer](https://www.arcgis.com/home/item.html?id=26ab5fad8d5d4258a7492a14de83bc0e) | — | unknown | no | licence not checked yet |
| Oklahoma (OK) | statewide | — | — | unknown | no | no statewide layer; county by county |
| Oregon (OR) | statewide | — | — | unknown | no | no statewide layer; county by county |
| Pennsylvania (PA) | statewide | [layer](https://www.pasda.psu.edu/uci/DataSummary.aspx?dataset=1696) | — | unknown | no | licence not checked yet |
| Rhode Island (RI) | statewide | — | — | unknown | no | no statewide layer; county by county |
| South Carolina (SC) | statewide | — | — | unknown | no | no statewide layer; county by county |
| South Dakota (SD) | statewide | — | — | unknown | no | no statewide layer; county by county |
| Tennessee (TN) | statewide | [layer](https://comptroller.tn.gov/office-functions/pa/gisredistricting/redistricting-and-land-use-maps/parcel-data.html) | — | unknown | no | licence not checked yet |
| Texas (TX) | statewide | [layer](https://geographic.texas.gov/stratmap/land-parcels.html) | — | unknown | no | licence not checked yet |
| Utah (UT) | statewide | [layer](https://gis.utah.gov/products/sgid/cadastre/parcels/) | — | unknown | no | licence not checked yet |
| Virginia (VA) | statewide | [layer](https://vgin.vdem.virginia.gov/datasets/virginia-parcels-local-schema-tables/about) | — | unknown | no | no statewide layer; county by county |
| Vermont (VT) | statewide | [layer](https://geodata.vermont.gov/pages/parcels) | — | unknown | no | licence not checked yet |
| Washington (WA) | statewide | [layer](https://geo.wa.gov/datasets/wa-geoservices::current-parcels/about) | — | unknown | no | licence not checked yet |
| Wisconsin (WI) | statewide | [layer](https://www.sco.wisc.edu/parcels/data/) | — | unknown | no | licence not checked yet |
| West Virginia (WV) | statewide | [layer](https://data.wvgis.wvu.edu/pub/Clearinghouse/planningLanduseCadastres/Parcels/) | — | unknown | no | licence not checked yet |
| Wyoming (WY) | statewide | [layer](https://ptd.wyo.gov/parcels/Wyoming_Parcels.zip) | — | unknown | no | licence not checked yet |

{/* parcel-coverage:end */}

</details>

<details>
<summary>Why not Neon, Databricks or Esri for the whole thing</summary>

- **Size.** Boundaries for one state run to gigabytes and would pass the Neon free tier. Databricks can hold them but
  costs money to process. A laptop and tippecanoe do the job for free.
- **ArcGIS.** The free ArcGIS Location Platform tier includes 250 MB of feature storage and 250 MB of tile storage
  ([pricing](https://location.arcgis.com/pricing/)). Small site maps fit; a state doesn't. Esri's
  [nonprofit program](https://www.esri.com/en-us/industries/nonprofit/nonprofit-program) offers discounted ArcGIS
  Online for 501(c)(3)s; ask them for current terms.
- **Regrid.** Its [Data with Purpose](https://regrid.com/purpose) program gives nonprofits one free standard snapshot
  for non-commercial use. Use it for analysis only, unless its licence says we may republish.

</details>
