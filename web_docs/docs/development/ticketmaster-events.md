---
title: Ticketmaster shows at public venues
sidebar_label: Ticketmaster shows
description: Why the site lists Ticketmaster shows only at public venues, how they are loaded, and how to take one down.
---

# Ticketmaster shows at public venues

## The rule

**The Events list shows a Ticketmaster show only when it is at a public venue in our registry** (owner, 2026-12-18,
#4556). A public venue is one in `public_venue`: run by a government, or in a public park or plaza
([Venue event calendars](./venue-event-calendars.md)). A show at a private club, bar or arena run as a business is never served: we are not a business
promotion site. There is no reader switch to show them all; adding one would be a new decision for the owner.

The check is in data, not in the page:

- `public_venue_ticketmaster` matches a Ticketmaster venue to one of our public venues: a reviewed row in the seed
  `public_venue_ticketmaster_seed.csv`, or the same name in the same place for a venue of high or medium confidence.
- `ticketmaster_event` marks `is_public_venue` from that match.
- `local_event` takes a Ticketmaster show only when `is_public_venue` is true, the show is on the venue's latest read,
  it has a date and a link, and it isn't cancelled or postponed. The dbt test
  `assert_local_event_ticketmaster_only_public_venues` fails the build if any other show gets through.

## Ticketmaster's terms

From the Discovery API terms (read 2026-12-18):

- 5,000 calls a day, at most 5 a second. We ask once a second.
- Data may be kept "for reasonable periods" and must be removed within 24 hours when Ticketmaster asks.
- No money may be made from it, so no affiliate links. The ticket link goes straight to Ticketmaster.
- Don't copy Ticketmaster's site or host its images. We store the name, date, time, venue and link only (the raw reply
  stays in bronze).
- The page credits the source: "Some shows at public venues are listed from Ticketmaster."
- The branding guide needs a login. Ask Ticketmaster about the credit wording before the list goes wider than this.

## Run it

The key is free: sign up at developer.ticketmaster.com, copy the Consumer Key from My Apps and put
`TICKETMASTER_API_KEY=...` in `.env`. It is never logged or committed; the run redacts it.

```bash
# 1. Find Ticketmaster's id for each public venue (skips venues searched in the last 30 days)
~/projects/open-navigator/.venv/bin/python -m ingestion.ticketmaster.discovery venues --state AL --city Tuscaloosa
# 2. Read upcoming shows, only for venues matched to a public venue
~/projects/open-navigator/.venv/bin/python -m ingestion.ticketmaster.discovery events --state AL
# 3. Rebuild
~/projects/open-navigator/.venv/bin/python -m hosting.dbt_guard -- build --select stg_ticketmaster_venue stg_ticketmaster_event public_venue_ticketmaster ticketmaster_event local_event
```

Both steps take `--dry-run` and `--limit`. Step 2 asks one venue at a time, so it never pulls Ticketmaster's whole
catalogue.

## Take a show down

When Ticketmaster or a venue asks, mark the show removed and rebuild:

```bash
~/projects/open-navigator/.venv/bin/python -m ingestion.ticketmaster.discovery remove <ticketmaster_event_id> --reason "asked by Ticketmaster"
```

The id goes into `bronze_ticketmaster_removed`. Later reads skip it and the mart leaves it out.

## Tables

| Table | Grain | Key |
| --- | --- | --- |
| `bronze.bronze_ticketmaster_venue` | one row per Ticketmaster venue we found | `ticketmaster_venue_id` |
| `bronze.bronze_ticketmaster_venue_search` | one row per public venue searched | `venue_id` |
| `bronze.bronze_ticketmaster_event` | one row per Ticketmaster event read | `ticketmaster_event_id` |
| `bronze.bronze_ticketmaster_venue_read` | one row per venue, its latest read | `ticketmaster_venue_id` |
| `bronze.bronze_ticketmaster_removed` | one row per show taken down | `ticketmaster_event_id` |
| `public_venue_ticketmaster` | one row per public venue and Ticketmaster venue matched | md5 of both ids |
| `ticketmaster_event` | one row per Ticketmaster event | `ticketmaster_event_id` |

Old rows are not cleared yet: how long to keep past shows is an open question for the owner.
