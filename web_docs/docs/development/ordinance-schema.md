---
title: Ordinance schema and status vocabulary
sidebar_label: Ordinance schema
---

# Ordinance schema and status vocabulary

Decision record for CORE-1.1, task CORE-1.1.1:
[ordinance text and status](https://github.com/getcommunityone/open-navigator/issues/237), in the
[CORE epic: meetings, legislation and officials](https://github.com/getcommunityone/open-navigator/issues/235).
Recorded November 13, 2026.

## What we chose

- **Two marts with enforced contracts.**
  - `ordinances` has one row per ordinance per jurisdiction per source platform, with primary key `ordinance_uid`
    and a foreign key to `jurisdictions`.
  - `ordinance_amendments` has one row per amendment, with primary key `amendment_uid` and a foreign key to
    `ordinances`.
  - Both build into `gold`, like every mart. `publish_public_serving` exposes them in `public` once the API serves
    them (task CORE-1.1.3).
- **A fixed status vocabulary, enforced by Postgres.** `status` is `introduced`, `awaiting_signature`, `signed`,
  `vetoed` or `failed`, or null. A CHECK constraint rejects anything else. The source's own label is kept verbatim in
  `status_raw`.
- **Every row is traceable.** `source_url` is required and must be an `http(s)` link: a second CHECK constraint.
  Rows without an identifier or a source link, and rows for an unknown jurisdiction, are left out of the mart.
  Warn-level tests on the staging models count them in every run.
- **The map never guesses.** The `ordinance_status_map` seed maps lowercased source labels to the vocabulary. It holds
  only unambiguous phrases ("signed by mayor", "vetoed", "failed to pass" and the like).
- **Empty until loaded.** The staging models read `bronze.bronze_ordinances` and `bronze.bronze_ordinance_amendments`
  only when those tables exist. Until the ingest (task CORE-1.1.2) creates them, the marts build empty and dbt runs
  keep passing.

## Why

- "Adopted" and "passed" mean final passage in a council–manager city, but "awaiting the mayor's signature" in a
  strong-mayor city. Mapping either one by default would show residents a status the record doesn't support, and the
  No Fabricated Data rule says an unknown is shown as unknown. Null with the raw label beside it is honest and
  checkable. The ingest decides per jurisdiction, from how that council actually publishes.
- Postgres enforces the vocabulary, the keys and the source link, so a loader bug fails loudly at build time instead
  of reaching a page.
- An empty table is a true answer before the data arrives ("no ordinances loaded yet"); stand-in rows would not be.

## How it was checked

dbt can't run in CI here, so the models were built against a throwaway Postgres 16, with dbt-postgres 1.11.

- **Without bronze tables:** both marts built empty.
- **With test rows:**
  - A re-loaded ordinance kept its newest row.
  - "Adopted" stayed null.
  - "  FAILED " mapped to `failed`.
  - The unknown jurisdiction and the row with no source link were left out, and the warn tests counted 3.
- **Direct inserts:** a status of "adopted" and an `ftp://` source link were both rejected by the CHECK constraints.

`tests/test_ordinance_schema.py` pins the contract in the model files.

## Detail API (CORE-1.1.3)

**2026-12-16, moved to `local_legislation` (#237, owner decision).** The one legislative item model (#2829,
[legislative-item-model.md](legislative-item-model.md)) replaces `ordinances` and `ordinance_amendments`, which were
never filled. They are not published, and the detail API and page read `local_legislation` instead.

`GET /api/ordinances/{local_legislation_id}` (`api/routes/ordinances.py`) serves one item whose `item_type` is
`ordinance` (an amendment is an ordinance with `item_subtype = ordinance_amendment`). A resolution or an unknown id is a
404.

- **`ordinance`:** `local_legislation_id`, `item_subtype`, `jurisdiction_id`, `jurisdiction_name`, `state_code`,
  `identifier`, `title`, `status` (the shared list: introduced, pending, passed, enacted, failed, vetoed, or `null` when
  the actions don't say), `status_raw` (the source's own words), `source_url` (the meeting record; only `http(s)`), and
  `introduced_date` and `final_action_date` as ISO dates.
- **`actions`:** from `local_legislation_action`, oldest first: `meeting_date`, `action` (introduced, first_reading,
  second_reading, adopted, failed, postponed, referred, other), `yes_count` and `no_count` when recorded, `action_text`,
  `source`, and the meeting it came from (`meeting_id` for Open Publica, `event_meeting_id` for our own meetings).
- **`actions_available`:** `false` when `local_legislation` is served but `local_legislation_action` isn't published
  yet (#4113 adds it to `publish_public_serving`). The actions are then unknown, not none, and the page says so.
- **No full text.** The model holds none, so none is served.

Blank text comes back `null`, never an empty string. While `local_legislation` isn't in `public` the route answers 200
with `available: false`. A database error is a 503. Tests: `tests/test_api_ordinance_detail_237.py`.

## Detail page (CORE-1.1.3)

`/ordinances/:ordinanceUid` (`web_app/src/pages/OrdinanceDetail.tsx`, client `web_app/src/api/ordinances.ts`). The
parameter keeps its name; its value is now the `local_legislation_id`.

- **Heading:** identifier and title, then the government ("An amendment to an ordinance · Testville, AL" for an
  amendment). **Status** in plain words; when it is null the page shows `status_raw` labelled as the source's wording,
  never a guess.
- **Body:** introduced and final-action dates; a link to the meeting record; "We don't hold the text of this ordinance
  yet"; and **What happened**, each action in plain words with its tally only where one was recorded ("Adopted, 5 to
  0"), the date, the source's words quoted, and **Open the meeting** (our analysed meeting, else its Open Publica
  meeting page). If the actions aren't published yet it says so instead of "No actions on record".
- **States:** loading; `available: false` shows "Ordinance records aren't published yet"; a 404 shows "Ordinance not
  found"; any other error shows a plain error line.

Tests: `web_app/src/pages/OrdinanceDetail.test.tsx`.

**Still to do (#237):** remove `ordinances`, `ordinance_amendments`, their staging models, bronze sources and the
`ordinance_status_map` seed (a dbt delete, held for the owner's merge); amendments listed under the ordinance they
amend once `local_legislation` carries that link; the ordinance text, once a source gives it.

## When to revisit

- When the ingest (CORE-1.1.2) lands the pilot councils' ordinances. Add their status labels to the seed, deciding
  "adopted" and "passed" per jurisdiction.
- If a source publishes a status the five words can't express.

## Retired (2026-12-16, #237)

The owner decided that `local_legislation` (#2829) replaces `ordinances` and `ordinance_amendments`. Neither was ever
filled or published. This change removes from the dbt project:

- the marts `ordinances` and `ordinance_amendments` (`dbt_project/models/marts/`), with their schema file;
- the staging models `stg_ordinances` and `stg_ordinance_amendments`;
- the bronze sources `bronze_ordinances` and `bronze_ordinance_amendments` (never created: their loader was not
  built), and the `ordinance_status_map` seed (the shared status list in `legislative_item_status_map` replaces it);
- their `protected_after_drop` tags. The 2026-11-30 plan's list of 315 stays as it was written, and the tag test leaves
  these four out by name.

It also adds `local_legislation_action` to `publish_public_serving` (filtered to the published states through
`local_legislation`), so the detail page can show what happened to an ordinance; until then the API reports
`actions_available: false`.

No other model refers to them. The relations already built in a warehouse (`gold.ordinances`,
`gold.ordinance_amendments`, the two staging views and the seed table) are not dropped by removing the models. The owner
drops them by hand when convenient; they are empty. The CORE-1.1.1 contract above is kept for the record.
