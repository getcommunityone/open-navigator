---
title: Library of Congress place names
description: Where a place's Library of Congress name heading comes from, how it's matched to our places, and how to run the loader.
sidebar_label: Library of Congress names
---

# Library of Congress place names

Issue: [#4756](https://github.com/getcommunityone/open-navigator/issues/4756).

The Library of Congress gives each place one established name in its Name Authority File, such as "Courtland (Ala.)",
"Riverside County (Calif.)" or "Queens (New York, N.Y.)". Libraries and the Internet Archive catalogue government
documents under these names. Democracy's Library items, for example, carry "Riverside County (Calif.). Planning
Department" as their creator. Holding the heading for each of our places lets us match those documents to the place.
The `place_loc_name` table holds it, one row per place.

## The source

1. **The ID, from Wikidata.** Wikidata's [P244](https://www.wikidata.org/wiki/Property:P244) property gives a place's
   Library of Congress name authority ID, such as `n81133394`. Statements Wikidata marks as deprecated are left out.
   Wikidata is CC0.
2. **The name, from the Library of Congress.** Each ID's record at
   `https://id.loc.gov/authorities/names/<id>.madsrdf.json`, where `authoritativeLabel` is the heading. Wikidata
   rarely quotes the heading itself (qualifier P1810): it did for 7 of 293 Alabama places with an ID on 2026-12-19, so
   the heading is always read from the Library of Congress. id.loc.gov data is a U.S. government work with no copyright
   restriction. Every row links to its record (`loc_url`).

The heading is never written by a model or filled in.

## Running the loader

```bash
python -m ingestion.wikidata.place_loc_names --dry-run      # count the places, no requests
python -m ingestion.wikidata.place_loc_names --limit 200    # the 200 largest places
python -m ingestion.wikidata.place_loc_names                # every cached Wikidata place
```

It asks about every cached Wikidata place (`data/cache/wikidata/<ST>/wikidata_enrichment_<type>.json`), largest first
by our own population, so a stopped run has done the places that matter most. Wikidata queries go 200 places at a time,
5 seconds apart (`--delay`). Each new ID's record is read right after its batch, one at a time, 1 second apart
(`--loc-delay`). Both identify as `open-navigator`. A 429 that says how long to wait is waited out once; a second one,
a 403, or a 429 with no time stops the run. Places and IDs answered in the last 30 days (`--skip-days`) aren't asked
again, and IDs a stopped run landed but didn't read are read first next time. A dropped
connection gets one more try after a minute; a second drop stops the run, and running it again carries on.

**Size.** The full run took about 12.5 hours, 23 to 24 December 2026, with `--source api --delay 10`: 56,154 places asked,
20,604 IDs found, and 20,597 different records read, all of which resolved. It was stopped by six dropped connections and
no refusals.

## What we hold

Local warehouse, 24 December 2026: `place_loc_name` has 20,085 rows.

| Places | With a heading | Share |
|---|---:|---:|
| Counties | 3,090 of 3,222 | 96% |
| Cities | 14,230 of 32,333 | 44% |
| Towns and townships | 2,765 of 36,421 | 8% |

## Tables

| Table | Grain | Key |
|---|---|---|
| `bronze.bronze_wikidata_place_loc_id` | one row per (Wikidata item, ID) ever seen | `wikidata_id`, `loc_id` |
| `bronze.bronze_wikidata_place_loc_id_check` | one row per Wikidata item asked | `wikidata_id` |
| `bronze.bronze_loc_name_authority` | one row per ID read, with its status and the record's own node | `loc_id` |
| `stg_wikidata__place_loc_id` (view) | the IDs in each item's last answer, with the Census geoid | |
| `stg_loc__name_authority` (view) | IDs that resolve (200) and are geographic authority headings | `loc_id` |
| `place_loc_name` (gold, published to `public`) | one row per place with a heading | `jurisdiction_id`, FK to `jurisdictions` |

Nothing is removed from bronze. An ID Wikidata drops leaves the staging view when the item's next answer lacks it. An ID
that stops resolving (404 or 410) is kept with its status and leaves `stg_loc__name_authority`.

**Matching.** As with [place nicknames](./wikidata-place-nicknames.md): a county joins on its 5-digit geoid, a city on
its 7-digit Census place geoid. A town or township joins on its state and 5-digit Census code, when no city has that code,
only one town in the state has it, and its name matches the heading's. The name check is there because Wikidata mixes up
some neighbouring townships: it gives Oxford Township, Ohio the record of a Washington Township.

The heading must also be in the place's own state. That left out 44 cities and counties whose Wikidata item points at
another place's record, such as "Berry (France)" for Berry, Alabama.

When Wikidata gives a place more than one ID that resolves, `place_loc_name` uses the lowest, so the choice is stable, and
lists the rest in `other_loc_ids`.

`place_loc_name` isn't in the Neon sync list. Publishing it there is a separate decision.

## Rate limits and recovery (#4839)

The first 200-place test succeeded at `2026-12-19 13:51:44 CST` (`200` places checked, `184` IDs landed and fetched from
`id.loc.gov`, `171` rows in `public.place_loc_name`). Two attempts to start the full run (`55,954` remaining places) were
rejected with HTTP `429` by `query.wikidata.org` on the very first query, before SPARQL execution:

- `2026-12-19 14:06:06.649 → 14:06:07.113 CST` (`464 ms`, `place_loc_names_4756_20261219T140600.log`)
- `2026-12-19 19:36:50.781 → 19:36:51.201 CST` (`420 ms`, `place_loc_names_4756_20261219T193632.log`; no other process
  on this machine was calling Wikidata at `19:36`)

Those runs pre-dated PR #4833's `Retry-After` logging, so whether Wikidata sent a wait time or body message wasn't
recorded. `place_loc_names.py` now logs the raw `Retry-After` header and a sanitized snippet of the `403`/`429` response
body, and raises `Blocked(...) from None` so tracebacks stay clean. Our shared `User-Agent`
(`open-navigator/1.0 (communityone.com/about)`) was not changed; changing how we identify ourselves (for example adding
a scheme or contact email for Wikimedia's User-Agent policy) is an owner decision.

**How it was solved.** The full run on 23 December used MediaWiki's separate `wbgetentities` API (`--source api`, up to 50
places per request) 10 seconds apart, and had no `429`. Use the same for the next one. After any `429`, wait at least a day
and try two small batches first:

```bash
python -m ingestion.wikidata.place_loc_names --source api --max-batches 2 --delay 10
python -m ingestion.wikidata.place_loc_names --source sparql --batch-size 50 --max-batches 2 --delay 10
```

If both live endpoints throttle, the official Wikidata JSON dump (`https://dumps.wikimedia.org/wikidatawiki/`) avoids
live query limits entirely. After a run, run
`hosting.dbt_guard -- build --select stg_wikidata__place_loc_id stg_loc__name_authority place_loc_name` and update
the counts on this page.

## Not covered yet

- Towns whose Census code is used by more than one town in the state, and towns whose name differs from the heading's.
- Places with no ID on Wikidata. A search of id.loc.gov by name and state could find many of them, but the match needs
  checking before it is trusted.
- Bodies and departments, such as "Tuscaloosa (Ala.). City Council". These are separate name records at the Library of
  Congress.
