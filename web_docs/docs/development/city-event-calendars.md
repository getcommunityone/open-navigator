---
title: City event calendars
sidebar_label: City event calendars
description: The registry of city event calendar sites, how a city's own events page is read, and how its events reach the local_event mart.
---

# City event calendars

Some cities keep their events on a site of their own. Tuscaloosa's is [LivePlay Tuscaloosa](https://liveplaytuscaloosa.com/city-events/)
("City of Tuscaloosa Arts and Entertainment"). We read it into the warehouse so its events show on the city's Events tab and
on `/events` ([Local events](./local-events.md)). Issue #4397; the venue crawler it builds on is
[Venue event calendars](./venue-event-calendars.md).

## The registry

The dbt seed `dbt_project/seeds/city_event_calendar_seed.csv` is the single source of truth, and the crawler reads the same
file. One row per calendar: `city_calendar_id` (primary key), `jurisdiction_id` (foreign key to `jurisdictions`),
`state_code`, `state`, `operator`, `website_url`, `calendar_url`, `read_method`. Today `read_method` is `cards` (the
events are listed as cards, one per event). The mart `city_event_calendar` adds when the page was last read
(`last_read_at`) and how many dated events the latest read lists (`events_listed`).

It starts with Tuscaloosa. **Other cities are candidates, not crawled.** List the cities whose own website links an events
calendar (found by the city-site discovery layer, `bronze.bronze_venue_city_site`) with:

```bash
python -m scrapers.venues.city_calendar --candidates
```

A candidate becomes a calendar only after a person reads its page, its robots.txt and its terms, and adds a seed row (and a
reader for its markup, with a test on a saved copy).

## What the crawler does

`python -m scrapers.venues.city_calendar [--calendar ID] [--dry-run]` fetches each calendar page once through the shared
`PoliteClient` (identifies as `open-navigator`, robots.txt first, at least 2 seconds apart, one request at a time) and
lands one row per card in `bronze.bronze_city_event` (PK `city_calendar_id`, `source_event_key`, `raw_html_sha256`).

- A card prints its date as text. A range ("Monday, November 23, 2026 through Sunday, January 3, 2027") is **one event**:
  `event_date` is the first day and `event_end_date` the last. A first date with no year takes the year of the next date
  that has one. A card with no calendar date ("Every Saturday") is skipped.
- The time is the clock time after the first date. A later time on a range is not kept, and no end time is made up.
- Links are stored, never followed. `linked_url` is where the card goes; `ticket_url` is the same link when the card's
  button reads "Tickets". `source_url` is the event's own page when the card links within the city site, otherwise the
  calendar page.
- Nothing is inferred about place. The cards print none, so `location` is empty unless the card links to a public venue's
  own website: then it is that venue (Chicago is at the Mercedes-Benz Amphitheater, not "LivePlay").

## Tables

1. `bronze.bronze_city_event`, then `stg_city_event` (view).
2. `city_event` (`gold`): one row per calendar, date and title (PK `city_event_id`); `venue_id` is a nullable foreign key to
   `public_venue`, set when the card links to that venue's website. `city_event_calendar` is the registry mart.
3. `local_event`: a `city` branch, `host_kind = city`, `host_name` = the city. **A show listed both here and on the venue's
   own calendar appears once:** the city row is left out when the same venue has an event on the same date, and the venue's
   row (with its gates time and Ticketmaster link) is served.

Build with named models only:

```bash
~/projects/open-navigator/.venv/bin/python -m hosting.dbt_guard -- build --select city_event_calendar_seed stg_city_event city_event city_event_calendar local_event
```

## Not read yet

The page also carries a calendar widget with hundreds of dated entries (weekly farmers markets, facility reservations,
weather closures). It lists places (for example Government Plaza) but mixes in private bookings, so only the events cards are
read. Reading the widget is a separate decision.
