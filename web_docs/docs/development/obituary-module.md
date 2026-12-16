---
title: Obituary module
description: How the obituary module stores and serves family photos (private storage, our own photo route) and how to switch the storage backend.
---

# Obituary module

Epic: [#3238](https://github.com/getcommunityone/open-navigator/issues/3238). Privacy rules for the notice text are on
[Obituary privacy](obituary-privacy.md). This page covers photos
([#3250](https://github.com/getcommunityone/open-navigator/issues/3250)); other parts of the module add their own
sections.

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
