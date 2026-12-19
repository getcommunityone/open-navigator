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

## Public pages (#3244)

Built in `web_app/src/pages/` and `web_app/src/api/obituaries.ts`, reading `GET /api/v1/public/obituaries`:

- **`/obituaries`** (`ObituaryDirectoryPage`): newest first, search `?q=`, town and state filters `?city=&state=`,
  `?page=`. The scope line names the active filter. Each card shows a licence badge and the attribution; with `?q=` it
  quotes the API's `match_snippet` with the matched words marked. With nothing published it shows "No notices have been
  published yet." and never a sample notice.
- **`/obituaries/:slug`** (`ObituaryNoticePage`): the served text, service details (a livestream link only if it is
  `http(s)`), share buttons and a **Reuse this notice** drawer with copy for plain text with the attribution, an HTML
  embed and the JSON API link. A notice that is not published shows "We have no published notice at this address."
- **`/obituaries/open-data`** (`ObituaryOpenDataPage`): the nonprofit mission, the CC BY 4.0 and CC0 terms, the API
  endpoints and parameters, the feed, the 100-requests-a-minute limit and the rule for living people.
- Every page carries a licence note. `NOTICES_CAN_BE_READ` in `ObituarySubmitPage.tsx` is now `true`, so
  `/obituaries/submit` shows the form.
- Tests: `web_app/src/pages/ObituaryPages.test.tsx`.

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

### Removal requests and retention (#3243, second slice)

- **`POST /api/obituaries/{id}/removal-request`** (public) takes `{email, reason}` and answers
  `202 {status: "received"}`. It saves a row in `obituary_removal_request` (one row per request; PK `request_id`, FK
  `obituary_id` → `obituary.id`; private `requester_email` and `reason`; `email_matches_submitter`; `status`
  `open|archived|dismissed`; `resolved_at`, `resolved_by`, `created_at`). The answer is the same whether or not the
  email matches the submitter's, so the route can't be used to test an email. An unknown id is a 404. The email and
  reason are never logged or returned publicly. A repeat while the same email's request on that notice is still open
  gets the same answer and saves nothing. Rate limit: 5 a minute per IP (the `/api/obituaries/` rule; the longer
  submit rule still wins for the form).
- **Admins:** `GET /api/admin/obituaries/removal-requests?status=open|archived|dismissed` (default `open`, oldest
  first) lists each request with the notice's slug, name and status, and whether the email matched.
  `POST /api/admin/obituaries/removal-requests/{request_id}/archive` takes the notice down (`archived`, `removed_at`)
  and closes the request in one click; `/dismiss` closes it and leaves the notice. A closed request is a 409.
- A request is honoured even when the email doesn't match, when the risk to the family is plausible (AGENTS.md,
  "Correction and removal"); the match only helps the admin decide.
- **Retention:** `python -m hosting.retention.obituary [--dry-run]` (`packages/hosting/src/hosting/retention/obituary.py`)
  sets `obituary.submitter_email` and `obituary_removal_request.requester_email` to NULL, and the request's free-text
  `reason` to empty, 90 days after `created_at`, and keeps the rest of each row. It is not scheduled yet: running it against Neon is the owner's step (see below).
- The new table is a runtime table in the API database: it is on migration 119's list, so the read-only
  `public_reader` role can't read it, and on `api/data_version.py`'s runtime list, so it never changes the data
  version.

**Decision (cloud worker 1, 2026-12-16):** removal requests get their own table rather than new columns on `obituary`,
because the API creates tables with `create_all`, which adds a new table but never alters an existing one. The admin
can also dismiss a request (spam), which leaves the notice as it is.

### The form page (#3243, third slice)

`/obituaries/submit` (`web_app/src/pages/ObituarySubmitPage.tsx`, checks in `web_app/src/api/obituarySubmit.ts`) posts
to `POST /api/obituaries/submit`.

**Closed for now (17 Dec 2026, #4255).** No page shows a published notice yet, so the form's page says notices aren't open
instead of asking a family to write one nobody could read. The form, the API and the review queue are unchanged. The change
that adds the directory (#3244) sets `NOTICES_CAN_BE_READ` to `true` in `ObituarySubmitPage.tsx` and links the form from it.

- **Fields:** the name of the person who died, date of birth (optional), date of death, town and state (optional),
  the notice (up to 20,000 characters), service details (date, time, place, address, an `https://` livestream link; all
  optional, and left out of the request when empty), the licence (CC BY 4.0 by default, or CC0) and the submitter's
  email.
- **The rights checkbox** reads "I confirm I have the rights to this text and photo and agree to release it under a free,
  open community license." The form won't send until it is ticked, and the API still refuses anything but `true`.
- **The privacy note** comes first and says, in plain words: the person who died is named in full; living people's
  names are shortened to a first name and an initial; children's and grandchildren's names, home addresses and health
  details are left out; a moderator reads every notice first; a notice can be taken down, but copies others have
  already taken can't be recalled; the email is never shown and is deleted after 90 days.
- **Honeypot:** a `website` field, hidden from people and screen readers, sent as typed; the API drops a filled one.
- **After sending** the page says the notice is waiting for review. A 429 reads "wait a minute", a 422 asks the person
  to check the dates, the state and the email, and any other failure asks them to try again later.
- The browser span `obituary.submit` carries no field of the form.

**Decision (cloud worker 1, 2026-12-16):** the form checks the same rules as the API (dates, state, `https://`
livestream, email shape, the rights box) before sending, so a person gets a message next to the field; the API stays
the authority. The page isn't linked from navigation yet; the obituary pages will link it when they ship.

### Not built yet (#3243)

- The moderation screen. Admin pages now live in agile-navigator (AGENTS.md); its screen calls the routes above.
- A schedule for `hosting.retention.obituary` (a workflow like `contact-retention.yml`), which writes to the API
  database, so the owner turns it on.
