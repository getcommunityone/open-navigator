---
title: Place photos from Wikimedia Commons
description: How each place's header photo is chosen from Wikidata and Wikimedia Commons, with its author and licence for the credit line.
sidebar_label: Place photos (Wikimedia Commons)
---

# Place photos from Wikimedia Commons

Owner issue: [#2327](https://github.com/getcommunityone/open-navigator/issues/2327).

The owner wants a header with a real photo of the town and a visible credit (author, licence, "via Wikimedia
Commons") (2026-12-07). With no photo, the header shows a plain background. A stock or invented image is never used.

## Choosing the file

The Wikidata downloader (`ingestion.wikidata.download`) caches each place's page banner (P948) and main image (P18) in
`data/cache/wikidata/<ST>/wikidata_enrichment_<type>.json`. When this was written, the cache held an image for 1,802
places and a banner for 524 (the issue, 2026-12-07). The cache covers only the states queried so far. For each place,
the banner wins, then the main image.

Owner, 2026-12-07: **nothing from Commons is dropped.** Commons accepts only free licences and the public domain, so
there is no licence filter. A file the Commons API doesn't have is left out, for example a lead image hosted on English
Wikipedia, which may be non-free fair use.

## Loading the credit

`python -m ingestion.wikidata.place_images --states AL` asks the Commons API (`prop=imageinfo`, `iiprop=url|size|extmetadata`,
a 1600 px thumbnail) for up to 50 files a request, one request at a time and 10 seconds apart, as `open-navigator`.
A 429 that says how long to wait (`Retry-After`, up to 15 minutes) is waited out once. A second one, a 403, or a 429 that
gives no time stops the run. Each answer is saved before the next request, and a later run asks only about places not
saved yet or whose Wikidata photo changed (`--refresh` asks about all of them again), so a stopped run loses nothing.
It lands one row per place in `bronze.bronze_wikidata_place_image`:

- **Keys:** `wikidata_id` (PK), `item_label`, `state_code`, `jurisdiction_type`, `fips_code`, `gnis_id`.
- **The file:** `source_property` (`P948` or `P18`), `file_name`, `image_url` (the 1600 px thumbnail) and
  `commons_page_url`.
- **The credit:** `credit_author` (Commons' Artist field reduced to its words, else its Credit field), `license` and
  `license_url`.
- **Size and date:** `width`, `height` and `fetched_at`.

On 2026-12-16 one run at 10 seconds apart read all 27,255 places in about 1 hour 40 minutes with no 429, and saved
27,156 rows (the rest were the same Wikidata item listed twice).

`--dry-run` counts the places with a file and makes no request.

## Serving the photo (2026-12-16)

`GET /api/jurisdiction/{jurisdiction_id}/photo` (`api/routes/place_photo.py`) answers
`{jurisdiction_id, available, photo}`, where `photo` has the `place_photo` columns or is `null`.

- The mart leaves out locator maps, flags, seals and documents (`is_map_or_flag` in `stg_wikidata__place_image`, from the
  file's type and name). It also drops the few real photos with such a word in their name.
- Until `place_photo` is published, `available` is `false` and `photo` is `null`.
- A place with no row has `photo: null`, and the header shows a plain background.
- The route checks the licence again: only public domain, CC0, CC BY and CC BY-SA (any version) are served. NC, ND,
  GFDL-only and unclear licences are left out. A file also needs a credit author and https image and Commons page
  links, or it isn't served.
- Tests: `tests/test_api_place_photo_2327.py`.

`PlacePhotoHeader` (`web_app/src/components/PlacePhotoHeader.tsx`, client `web_app/src/api/placePhoto.ts`) draws the
photo with the credit line "Photo: \<author\>, \<licence\>, via Wikimedia Commons", the author linked to the Commons page and
the licence to its deed. The place card goes over the photo as `children`. With no photo, or one that fails to load, it draws a plain background
and no credit. Tests: `PlacePhotoHeader.test.tsx`. It is the banner of every [Your town page](../development/your-town-pages.md).

Contract choice (cloud worker 2, 2026-12-16): no single "place endpoint" exists today, so the photo has its own route
under `/api/jurisdiction/{id}/`, next to `/documents` and `/meeting-documents`, and `available` tells "mart not built"
from "no photo".

## The mart (2026-12-16)

`stg_wikidata__place_image` cleans `bronze.bronze_wikidata_place_image`, and `place_photo` (gold, published to
`public` by `publish_public_serving`) keeps one row per jurisdiction:

- **Grain and keys:** PK `place_photo_id` (`'place_photo:' || jurisdiction_id`), FK `jurisdiction_id` →
  `jurisdictions`, unique. Columns: `image_url`, `credit_author`, `license`, `license_url`, `commons_page_url`,
  `source_property`, plus `wikidata_id`, `file_name`, `width`, `height` and `fetched_at` for provenance.
- **Join:** a county on its 5-digit FIPS (Wikidata P882), a city on its 7-digit Census place code (P774, state +
  place). School districts and states get no photo here.
- **Kept:** public domain, CC0, CC BY and CC BY-SA files with a named author and https links (the same rule the API
  checks again). NC, ND or unclear licences are left out.
- **One per place:** the banner (P948) first, then the wider file, then the lowest Wikidata id.
- Contract: `dbt_project/contracts/place_photo.odcs.yaml`.

Decision (cloud worker 5, 2026-12-16): the join is on FIPS only; GNIS isn't in `jurisdictions`, so a place whose
Wikidata item has no FIPS gets no photo rather than a guessed match.

## Still to do

- Run the loader, and fill the cache nationwide first, one SPARQL request per state.
- Build `place_photo` on the warehouse and publish it (the mart's PR waits on the owner's dbt rebuild).
- Done (#4204): `PlacePhotoHeader` is at the top of every [Your town page](../development/your-town-pages.md), with its credit.
