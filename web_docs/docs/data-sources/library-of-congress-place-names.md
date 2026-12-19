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
again, and IDs a stopped run landed but didn't read are read first next time.

**Size.** 56,154 places, 281 Wikidata queries. On 2026-12-19 the 200 largest places took 4 minutes 31 seconds: 183
had an ID, and all 184 records resolved as geographic headings. That's about 1.5 seconds a record. In Alabama, 39% of
places had an ID, so a full run is roughly 22,000 records, about 9 hours.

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
its 7-digit Census place geoid. When Wikidata gives a place more than one ID that resolves, `place_loc_name` uses the
lowest, so the choice is stable, and lists the rest in `other_loc_ids`.

`place_loc_name` isn't in the Neon sync list. Publishing it there is a separate decision.

## Not covered yet

- Places with no ID on Wikidata. A search of id.loc.gov by name and state could find many of them, but the match needs
  checking before it is trusted.
- Bodies and departments, such as "Tuscaloosa (Ala.). City Council". These are separate name records at the Library of
  Congress.
