---
title: Obituary module
description: How the obituary module serves published notices to anyone (the free public API and RSS feed) and stores family photos (private storage, our own photo route).
---

# Obituary module

Epic: [#3238](https://github.com/getcommunityone/open-navigator/issues/3238). Privacy rules for the notice text are on
[Obituary privacy](obituary-privacy.md). This page covers the free public API and feed
([#3242](https://github.com/getcommunityone/open-navigator/issues/3242)) and photos
([#3250](https://github.com/getcommunityone/open-navigator/issues/3250)); other parts of the module add their own
sections.

## Free public API and RSS feed (#3242)

Anyone may read published notices, with no key and no paywall, from any site's browser code. Built in
`api/routes/public_obituaries.py`:

- **`GET /api/v1/public/obituaries`**: `page` (from 1), `limit` (1 to 100, default 20), `q` (full-text search on the
  name and the text: Postgres `websearch_to_tsquery`), `city`, `state_code` and `since_date` (a death date on or after
  it). Newest `published_at` first. Answers `{items, page, limit, total}`. With `q`, each item also has
  `match_snippet`, a verbatim passage with the matched words in `<mark>` (`ts_headline`).
- **`GET /api/v1/public/obituaries/{id_or_slug}`**: one notice. Pending, archived or removed notices are 404.
- **`GET /obituaries/feed.xml`**: RSS 2.0, the latest 50 notices, with `atom:link rel="self"`. FastAPI serves it
  outside `/api`; nginx (`.huggingface/nginx.conf`) and Vite (`web_app/vite.config.ts`) pass it to the API.
- **Each item** (`PublicObituary`): `id`, `slug`, `url`, `full_name`, `birth_date`, `death_date`, `age`, `city`,
  `region`, `state_code`, `state`, `obituary_text`, `photo_url`, `service_details` (only `date`, `time`,
  `location_name`, `address`, `livestream_url`), `source` (`{type: 'partner', name, website_url}` or
  `{type: 'family'}`), `license_type`, `license_url`, `attribution` (for example "Obituary of Jane Doe, from Smith
  Funeral Home via CommunityOne, CC BY 4.0"), `published_at`, `updated_at`.
- **Served only when** `status = 'published'`, `published_at` is set and `removed_at` is empty. Each item is built
  field by field, so `submitted_text`, `submitter_email`, `privacy_flags` and the review columns never appear (a test
  checks every route).
- **Open CORS on these paths only**: `api/public_cors.py` (`PublicCORSMiddleware`) sits outside the site's
  `CORSMiddleware`. It answers preflights itself and sends `Access-Control-Allow-Origin: *`, never
  `Access-Control-Allow-Credentials`, and exposes `Retry-After`. Every other route keeps the origin allowlist (tested).
- **Rate limit**: 100 requests a minute per IP on both paths (`api/main.py` rules), 429 with `Retry-After` beyond it.
- **Caching**: `Cache-Control: public, max-age=300`. The routes are not on the API's response cache allowlist.
- Tests: `tests/test_public_obituaries_3242.py` (the served app, SQLite) and
  `tests/db/test_public_obituaries_db_3242.py` (the Postgres search and highlight).

Not done yet: the W3C Feed Validation Service check. It needs the feed live at a public address, so run it once the
feed is deployed and paste the result into #3242.

## Photos

Families (and partners) may add one photo to a notice. The owner decided on 2026-12-11 to keep photos in the
CommunityOne Google Drive at first. Drive isn't a web host, so it keeps the files privately and our API serves them at
a stable address of our own. Storage can move later (for example to blob storage) without breaking reusers' links.

### Built so far (#3250, first slice)

`packages/core-lib/src/core_lib/obituary_photos/`:

- **`clean_photo(data, content_type) -> CleanPhoto`.** Accepts JPEG, PNG or WebP of at most 5 MB and checks that the
  contents match the type. It turns the photo upright from its EXIF orientation, shrinks it so neither side is over
  1200 px (never enlarges), and re-encodes it from the pixels alone, so EXIF, GPS location and other metadata are
  gone. A bad upload raises `PhotoRejected` with a message the family can read.
- **`PhotoStore`**: `put(obituary_id, data, content_type) -> key`, `get(key)`, `archive(key)`. Files are named
  `<obituary_id>.<ext>`, kept under `published/` and moved to `archived/` when a notice is archived. Nothing is
  deleted.
- **`FakePhotoStore`** keeps files in memory for tests.
- **Switching storage:** `OBITUARY_PHOTO_STORE=fake|drive` (`get_photo_store`). `fake` is the default. `drive` raises
  `PhotoStoreConfigError` until `DrivePhotoStore` is built, so a missing backend never falls back silently. A new
  backend is one class with the three methods, plus one value in `STORES`.
- Tests: `packages/core-lib/tests/test_obituary_photos.py` (images generated in the test, nothing touches Drive).

### Storage (owner set up, 2026-12-11)

The shared drive `open-navigator-obituary-photos` holds the folders `published/` and `archived/`. A service account is
its Content manager. Local settings are in `.env` (`OBITUARY_PHOTO_*`); the production secret is #3254.

### Not built yet

- `DrivePhotoStore` (the shared drive above, folder IDs from settings, account checked before the first upload).
- `photo_key` and `photo_status` (`none`, `pending`, `approved`) on `obituary`. These wait for the notice tables
  (#3241, #3243).
- `POST /api/obituaries/{id}/photo` and `GET /api/v1/public/obituaries/{id}/photo`. The public route serves with
  `Cache-Control: public, max-age=86400` and a disk cache, and answers 404 unless the notice is published and its photo
  approved. `photo_url` in responses points at it.
- Approve and reject actions in the moderation queue (#3243).
