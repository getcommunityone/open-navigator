---
title: "Conferences from CoC Alliance"
description: "How homelessness and housing conferences from cocalliance.org are ingested nightly, modelled in dbt and mapped (#2181)."
tags: [conferences, homelessness, ingestion, dbt]
---

# Conferences from CoC Alliance

Issue #2181. Source and permission: [CoC Alliance in the citations](../data-sources/citations.md#coc-alliance).

## Pipeline

1. `python -m ingestion.conferences.cocalliance` fetches https://cocalliance.org/conferences/ once (User-Agent
   `open-navigator (civic data; +https://www.communityone.com)`), reads the schema.org `Event` JSON-LD and lands each
   event raw in `bronze.bronze_conference_cocalliance` (`raw_event jsonb`, `source_url`, `scraped_at`,
   `scrape_batch_id`). A 403, 429 or any non-200 ends the run without a retry. `--dry-run` parses and writes nothing.
   It is step 2c of the nightly crawl (one request, no cost).
2. dbt `stg_cocalliance__conference` keeps the latest scrape batch and parses the location string
   ("Venue, City, ST") into `venue_name`, `city` and `state_code`. A placeholder such as "City not posted yet"
   leaves city and state null.
3. dbt mart `conference`: one row per conference edition, PK `conference_id` = `md5('cocalliance|' || name || '|' || start_date)`.
   City and state are matched to our own `jurisdictions` mart (city or town, most populous on a name tie) for
   `jurisdiction_id`, `latitude` and `longitude`. There is no external geocoder.
4. dbt mart `conference_topic_link`: PK (`conference_id`, `topic_id`); every conference links to topic 100018
   (homelessness-and-shelters) with `match_basis = 'source_list'`.

## Scope rule

The source has no scope field. `scope` is `'national'` when the title or organizer contains the word "national",
or the event is in DC; otherwise `'state'`.

## Served as

Both marts build in `gold` and are published to `public` by `publish_public_serving`.
