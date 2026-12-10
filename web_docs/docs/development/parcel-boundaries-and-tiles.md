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
