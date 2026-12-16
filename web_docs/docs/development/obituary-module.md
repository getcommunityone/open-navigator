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

## Family submissions and moderation (#3243)

Families, and funeral homes without an API, send a notice through a form. It is never live on arrival: a moderator
approves it first.

### Built so far (#3243, first slice: the API)

`api/routes/obituaries.py`, tests in `tests/test_api_obituary_submit.py`.

- **`POST /api/obituaries/submit`** (public) takes `full_name`, `birth_date?`, `death_date`, `age?`, `city?`,
  `state_code?`, `obituary_text`, `service_details?` (`date`, `time`, `location_name`, `address`, `livestream_url`),
  `license_type` (`CC-BY-4.0` by default, or `CC0`), `rights_confirmed` and `submitter_email`. It answers
  `201 {id, status: "pending_review"}`.
  - Nothing is saved unless `rights_confirmed` is the JSON value `true`. False, missing, `"true"`, `"yes"` or `1` are
    a 422, and the table's CHECK is the second guard.
  - The privacy check (`redact()`, [Obituary privacy](obituary-privacy.md)) writes the served `obituary_text` and the
    `privacy_flags`. The submitted text and the email are stored privately and never returned.
  - **Honeypot:** the form's hidden `website` field. A filled one gets the same 201 answer and nothing is saved, so a
    bot learns nothing.
  - **Rate limit:** 5 a minute per IP, bursts of 2 (`/api/obituaries/submit` rule in `api/main.py`,
    [Rate limits](rate-limits.md)).
- **Moderation (admins only, `require_admin`):**
  - `GET /api/admin/obituaries?status=pending_review|published|archived` (default `pending_review`, oldest first):
    the submitted and served text side by side, with the flags. The submitter's email is not in it.
  - `POST /api/admin/obituaries/{id}/approve`, `/reject` and `/archive`, each with an optional
    `{obituary_text}`. On approve it replaces the served text after the same privacy check as the form (`redact()`
    runs again and the flags are refreshed); reject and archive ignore it. Approve publishes a pending notice. Reject archives a pending
    notice without publishing it. Archive takes any notice down and sets `removed_at`. Nothing is deleted. A second
    approve or archive is a 409.

**Decision (cloud worker 7, 2026-12-16):** the table allows only `pending_review`, `published` and `archived`, so a
rejected notice is stored as `archived` with `reviewed_at` set and no `published_at` or `removed_at`. That tells a
rejection (never published) from a takedown (`removed_at` set) without a new status value. The reviewer is stored as
`user:<id>`, not an email.

### Not built yet (#3243)

- The form page at `/obituaries/submit`, with the rights checkbox and the plain-words privacy note.
- The moderation screen. Admin pages now live in agile-navigator (AGENTS.md); its screen calls the routes above.
- `POST /api/obituaries/{id}/removal-request` with `{email, reason}`, and a one-click archive for it.
- Retention: clear `submitter_email` 90 days after submission.
