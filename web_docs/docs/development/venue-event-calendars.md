---
title: Venue event calendars
sidebar_label: Venue event calendars
description: The public-venue registry, the rules the crawler follows, and how to add a venue.
---

# Venue event calendars

Issue [#3380](https://github.com/getcommunityone/open-navigator/issues/3380). A place page can say what is on at
its amphitheater, park or civic center by reading the venue's own calendar. The shows reach the site through [Local events](./local-events.md).

## The registry

The dbt seed `dbt_project/seeds/public_venue_seed.csv` lists the public venues to crawl, one row per venue. The crawler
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
- A 403 or a bot-check page over the VPN gets one retry from the home line, once per host, with the same identity
  (AGENTS.md, #2555, #3394). If it answers, the host is read from the home line from then on. A 403 after that, or any
  429, stops the venue. Nothing retries with another identity.
- **Never fetches Ticketmaster or any ticket seller.** The ticket link is stored, not followed (`scrapers.venues.fetch.TICKET_HOSTS`).
  Ticketmaster's own Discovery API, called with our key and only for public venues, is a separate source:
  [Ticketmaster shows at public venues](./ticketmaster-events.md).
- Read order: schema.org `Event` JSON-LD, else an ICS feed the page lists, else the listing markup. The Mercedes-Benz page has no event JSON-LD or feed, so it is read as a page.
- A date printed without a year resolves to its next occurrence on or after the fetch date, with `date_inferred = true`. A printed weekday ("Thu, Apr 1") picks the year it fits.
- Only the local warehouse is written (`OPEN_NAVIGATOR_DATABASE_URL` on localhost). Never Neon or Lakebase.

## Tables

1. `bronze.bronze_venue_event`: one row per listing per page version (PK `venue_id`, `source_event_key`, `raw_html_sha256`). Raw title, date text, times, `ticket_url`, `source_url`, `fetched_at`, `first_fetched_at`.
2. `stg_venue_event` (view), then the mart `venue_event` in `gold`: one row per event on a date (PK `venue_event_id`). A show that drops off the calendar stays with `on_calendar = false`. `venue_id` is checked by a relationships test, because a seed table has no unique key Postgres could enforce as a foreign key.

Build with named models only: `dbt build --select public_venue_seed stg_venue_candidate public_venue stg_venue_event venue_event`.

## Add a venue

1. Confirm it is public, and read its robots.txt and terms.
2. Add a row to `public_venue_seed.csv` with a real `jurisdiction_id` from `gold.jurisdictions`.
3. If it publishes JSON-LD `Event` or an ICS feed, use that `read_method`. Otherwise add a `page` reader in `scrapers/venues/parse.py` and a test on a saved copy of the page under `packages/scrapers/tests/fixtures/venues/`.
4. Run the crawl with `--dry-run`, then for real, then build the three dbt models.

## Discovery (part 2): our meetings and city websites

`python -m scrapers.venues.discover --state AL [--layer meetings|city_site] [--dry-run] [--concurrency 8]`
(modules `names.py`, `citysite.py`, `discover.py`, `candidates.py`). It writes `bronze.bronze_venue_candidate`, one row
per candidate per source (PK `source`, `jurisdiction_id`, `candidate_key`), and `bronze.bronze_venue_city_site`, one row
per city website read. OpenStreetMap and Wikidata (layers 1 and 2) come later.

**Layer `meetings`** reads place names from `gold.meeting_reading_mention` (kinds place, organization, project). A name
is venue-like by code pattern: amphitheater, bandshell, performing arts, civic center, coliseum, arena, auditorium,
community or recreation center, fairgrounds, plaza, stage (strong kinds) and park (lower confidence). Roads ("Amphitheater
Road"), departments ("Park Board", "Park and Rec"), generic types ("RV Park", "Industrial Park", a bare "Civic Center")
and title-led or person-named names are dropped. Spelling variants merge conservatively, inside one jurisdiction: equal
after folding case, punctuation, possessives and spellings (Amphitheatre/Amphitheater, Centre/Center); or a shorter name
whose distinguishing words are a contiguous run of one longer name of the same kind ("Benz Amphitheater" into
"Tuscaloosa Mercedes-Benz Amphitheater"). With two different longer names that do not nest, nothing merges. A seeded
venue's `name_variants` fold a candidate into the seed row (`matched_venue_id`). `meeting_count` is distinct meetings:
the readings that name it, plus transcripts in `gold.event_documents` of the same city that contain the phrase.

**Layer `city_site`** reads each city's own website (cities with a `website_url` in `gold.jurisdictions`). A government
site: identifies as `open-navigator`, robots.txt first, one request at a time per hostname at least 2 seconds apart (up
to 8 cities in parallel, never two requests to one hostname at once), no login, no bot-check bypass, no headless browser;
a 403 or 429 stops that site and is remembered. At most 6 requests a city, robots.txt included: homepage, then for a
CivicPlus site `/Facilities` (facility name, address, detail page), `/calendar.aspx` (its iCalendar and RSS links) and,
when the calendar lists no feed, a probe of `/iCalendar.aspx`. Another platform is recorded by name with the homepage's
own calendar or events link only. Raw responses are cached under `data/cache/venues/<state>/<jurisdiction_id>/`
(`VENUE_CACHE_DIR` overrides the root), so a re-run makes no request it already made.

## The registry model

`public_venue` (dbt, gold, PK `venue_id`, FK `jurisdiction_id`) unions the curated seed with the discovered candidates.
The seed was renamed `public_venue_seed`; its `venue_id` values are unchanged, so the crawler and `venue_event` still find
the amphitheater. A discovered venue's id is `<candidate_key>_<jurisdiction_id>`. Columns: the seed's, plus `source`
(`seed`, `meeting`, `city_site` or a comma list), `confidence`, `meeting_count`, `venue_kind`, `address`,
`calendar_feed_url`. `venue_event.venue_id` is now a foreign key to it.

Confidence: **high** = curated, or a venue-type name on the city's own facility list or in 2 or more meetings;
**medium** = a venue-type name in one meeting, a park on a facility list or in 3 or more meetings; **low** = the rest
(for example a facility whose name carries no venue word). A meeting count is a size, not a trend.

A city's own events page (not a venue's) is read by `scrapers.venues.city_calendar`: see [City event calendars](./city-event-calendars.md).
