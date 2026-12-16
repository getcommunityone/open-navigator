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
a 1600 px thumbnail) for up to 50 files a request, one request at a time, as `open-navigator`. A 403 or 429 stops it.
It lands one row per place in `bronze.bronze_wikidata_place_image`:

- **Keys:** `wikidata_id` (PK), `item_label`, `state_code`, `jurisdiction_type`, `fips_code`, `gnis_id`.
- **The file:** `source_property` (`P948` or `P18`), `file_name`, `image_url` (the 1600 px thumbnail) and
  `commons_page_url`.
- **The credit:** `credit_author` (Commons' Artist field reduced to its words, else its Credit field), `license` and
  `license_url`.
- **Size and date:** `width`, `height` and `fetched_at`.

`--dry-run` counts the places with a file and makes no request.

## Still to do

- Run the loader, and fill the cache nationwide first, one SPARQL request per state.
- The `place_photo` mart (one row per jurisdiction; PK `place_photo_id`, FK `jurisdiction_id`, joined on FIPS or GNIS),
  published to `public`.
- The place API's `photo` field and the header with its credit line.
