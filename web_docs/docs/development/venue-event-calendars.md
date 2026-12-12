---
title: Venue event calendars
sidebar_label: Venue event calendars
description: The public-venue registry, the rules the crawler follows, and how to add a venue.
---

# Venue event calendars

Issue [#3380](https://github.com/getcommunityone/open-navigator/issues/3380). A place page can say what is on at
its amphitheater, park or civic center by reading the venue's own calendar. Display is wired in #3362, not here.

## The registry

The dbt seed `dbt_project/seeds/public_venue.csv` lists the public venues to crawl, one row per venue. The crawler
reads the same file, so a venue is added in one place.

| Column | Meaning |
|---|---|
| `venue_id` | Primary key, text. |
| `venue_name`, `name_variants` | Display name and the other names meetings use (a `text[]` literal such as `{"Benz Amphitheater"}`; feeds #3256). |
| `jurisdiction_id`, `state_code`, `state` | The city or county; `jurisdiction_id` is a foreign key to `jurisdictions`. |
| `operator`, `website_url`, `calendar_url` | Who runs it, and where its calendar lives. |
| `read_method` | `jsonld`, `ics` or `page`. |

Only public venues are listed: run by a government, or in a public park or plaza. A private venue is added only when
it publishes an official feed or API. First row: Mercedes-Benz Amphitheater, Tuscaloosa, AL (operated by the City of Tuscaloosa).

## What the crawler does

`python -m scrapers.venues.crawl [--venue ID] [--dry-run]` (library: `packages/scrapers/src/scrapers/venues/`).

- Fetches through the shared `PoliteClient`: identifies as `open-navigator`, reads robots.txt first and refuses a disallowed URL, one request at a time per host, at least 2 seconds apart.
- A 403, a 429 or a bot-check page stops the venue. Nothing retries with another identity.
- **Never fetches Ticketmaster or any ticket seller.** The ticket link is stored, not followed (`scrapers.venues.fetch.TICKET_HOSTS`).
- Read order: schema.org `Event` JSON-LD, else an ICS feed the page lists, else the listing markup. The Mercedes-Benz page has no event JSON-LD or feed, so it is read as a page.
- A date printed without a year resolves to its next occurrence on or after the fetch date, with `date_inferred = true`. A printed weekday ("Thu, Apr 1") picks the year it fits.
- Only the local warehouse is written (`OPEN_NAVIGATOR_DATABASE_URL` on localhost). Never Neon or Lakebase.

## Tables

1. `bronze.bronze_venue_event`: one row per listing per page version (PK `venue_id`, `source_event_key`, `raw_html_sha256`). Raw title, date text, times, `ticket_url`, `source_url`, `fetched_at`, `first_fetched_at`.
2. `stg_venue_event` (view), then the mart `venue_event` in `gold`: one row per event on a date (PK `venue_event_id`). A show that drops off the calendar stays with `on_calendar = false`. `venue_id` is checked by a relationships test, because a seed table has no unique key Postgres could enforce as a foreign key.

Build with named models only: `dbt build --select public_venue stg_venue_event venue_event`.

## Add a venue

1. Confirm it is public, and read its robots.txt and terms.
2. Add a row to `public_venue.csv` with a real `jurisdiction_id` from `gold.jurisdictions`.
3. If it publishes JSON-LD `Event` or an ICS feed, use that `read_method`. Otherwise add a `page` reader in `scrapers/venues/parse.py` and a test on a saved copy of the page under `packages/scrapers/tests/fixtures/venues/`.
4. Run the crawl with `--dry-run`, then for real, then build the three dbt models.

Discovery of venues across all cities (OpenStreetMap, Wikidata, our meetings, city sites) is a later part of #3380.
