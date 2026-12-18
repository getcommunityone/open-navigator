---
title: Ticketmaster shows at public venues
sidebar_label: Ticketmaster shows
description: Why the site lists Ticketmaster shows only at public venues, how they are loaded, and how to take one down.
---

# Ticketmaster shows at public venues

## The rule

**The Events list shows a Ticketmaster show only at a public venue a government runs, and a person has checked
each venue** (owner, 2026-12-18, #4556). A show at a private club, bar, hotel, racetrack or arena run as a business is
never served: we are not a business promotion site. There is no reader switch to show them all; adding one would be a
new decision for the owner.

Nothing is matched by name alone. A city's room list holds generic names ("Chapel", "Chamber", "Main Arena") that a
business in the same town can share, and a place named only in meetings may be a business (Barber Motorsports Park, a
comedy club, a hotel). So:

- **Search.** The `venues` step searches Ticketmaster for each public venue with a known operator (curated, or on the
  city's own facility pages) in a city or town that is a government, or for one venue by `--venue-id` (for a county
  venue, a public university's arena, or a place named in meetings).
- **Review.** The `candidates` step prints what the search found beside our venue: name, operator, address. A person
  adds a row to `dbt_project/seeds/public_venue_ticketmaster_seed.csv` (`venue_id, ticketmaster_venue_id, note`) only
  when a government runs the venue (checked on its own site) and the addresses are the same building. The note says who
  runs it, how that was checked, and when.
- **Read.** The `events` step asks Ticketmaster only for the reviewed venues' events.
- One Ticketmaster venue is one public venue (a `unique` test on the seed and the mart).

`local_event` then takes a Ticketmaster show only when it is on the venue's latest read, has a date and a link, and
isn't cancelled or postponed. The same show at the same venue on the same day is served once (Ticketmaster keeps more
than one record for some buildings). On a day the venue's own calendar, or the city's calendar at that venue, lists an
event there, that calendar is served instead. Two more filters, in `ticketmaster_event`:

- `is_add_on`: parking passes, VIP or premium packages, suites and other add-ons Ticketmaster sells as their own event.
- `is_left_out_kind`: anything Ticketmaster doesn't file under Music, Sports, Arts & Theatre or Film (Miscellaneous and
  unclassified listings, where talks, dinners and expos sit), and anything religious, political or a fundraiser by any
  of its classifications or its title (worship, gospel, bible, service, benefit, gala, dinner, rally, campaign, ballot,
  party names and similar), plus Spoken Word, "An Evening with", "in conversation" and book tours, where candidates and
  pundits appear. The site lists no worship services, fundraisers or events for a candidate, party or ballot
  measure ([Nonprofit law and neutrality](./nonprofit-law-and-neutrality.md)), and when we can't tell, we leave it out.
  This also drops some ordinary shows; that is the safe side.

The dbt test `assert_ticketmaster_served_only_at_government_run_venues` fails the build if a served show's venue isn't
in the reviewed seed, or if an add-on or left-out listing is served.

## Ticketmaster's terms

From the Discovery API terms (read 2026-12-18):

- 5,000 calls a day, at most 5 a second. We ask once a second.
- Data may be kept "for reasonable periods" and must be removed within 24 hours when Ticketmaster asks.
- No money may be made from it, so no affiliate links. The ticket link goes straight to Ticketmaster.
- Don't copy Ticketmaster's site or host its images. We store the name, date, time, venue and link only (the raw reply
  stays in bronze).
- Every list that shows a Ticketmaster show credits it: "Some shows at public venues are listed from Ticketmaster."
  under a mixed list (the Events tab, /events, the town front page), or "From Ticketmaster, read …" when every show
  listed is from Ticketmaster.
- The branding guide needs a login. Ask Ticketmaster about the credit wording before the list goes wider than this.

## Run it

The key is free: sign up at developer.ticketmaster.com, copy the Consumer Key from My Apps and put
`TICKETMASTER_API_KEY=...` in `.env`. It is never logged or committed; the run redacts it.

```bash
PY=~/projects/open-navigator/.venv/bin/python
# 1. Search Ticketmaster for public venues (skips venues searched in the last 30 days)
$PY -m ingestion.ticketmaster.discovery venues --state AL --city Tuscaloosa
#    or one venue a government runs that has no known operator in our list yet
$PY -m ingestion.ticketmaster.discovery venues --state AL --venue-id <public venue_id>
# 2. Review what it found; add confirmed rows to dbt_project/seeds/public_venue_ticketmaster_seed.csv
$PY -m ingestion.ticketmaster.discovery candidates --state AL --city Tuscaloosa
# 3. Load the reviewed rows
$PY -m hosting.dbt_guard -- build --select public_venue_ticketmaster_seed public_venue_ticketmaster
# 4. Read upcoming shows, only for reviewed venues
$PY -m ingestion.ticketmaster.discovery events --state AL
# 5. Rebuild the list
$PY -m hosting.dbt_guard -- build --select stg_ticketmaster_venue stg_ticketmaster_event ticketmaster_event local_event
```

`venues`, `events` and `remove` take `--dry-run`, which writes nothing; `venues` also takes `--limit`. `candidates` and
`remove` need no key. `events` asks one reviewed venue at a
time, so it never pulls Ticketmaster's whole catalogue. A venue with more than 1,000 upcoming events is cut at
Ticketmaster's result window, and the run says so.

## Take a show down

When Ticketmaster or a venue asks, mark the show removed and rebuild:

```bash
~/projects/open-navigator/.venv/bin/python -m ingestion.ticketmaster.discovery remove <ticketmaster_event_id> --reason "asked by Ticketmaster"
```

The id goes into `bronze_ticketmaster_removed`. The show leaves the site at the next rebuild, later reads skip it, and
the mart leaves it out. Its stored copy in `bronze_ticketmaster_event` (name, link, raw reply) stays until a cleanup
step exists; that step, and how long to keep past shows, wait on the owner.

## Tables

| Table | Grain | Key |
| --- | --- | --- |
| `bronze.bronze_ticketmaster_venue` | one row per public venue searched and Ticketmaster venue it returned | `venue_id`, `ticketmaster_venue_id` |
| `bronze.bronze_ticketmaster_venue_search` | one row per public venue searched | `venue_id` |
| `bronze.bronze_ticketmaster_event` | one row per Ticketmaster event read | `ticketmaster_event_id` |
| `bronze.bronze_ticketmaster_venue_read` | one row per venue, its latest read | `ticketmaster_venue_id` |
| `bronze.bronze_ticketmaster_removed` | one row per show taken down | `ticketmaster_event_id` |
| `public_venue_ticketmaster` | one row per Ticketmaster venue a person matched to a public venue | md5 of both ids (`ticketmaster_venue_id` unique) |
| `ticketmaster_event` | one row per Ticketmaster event | `ticketmaster_event_id` |

Old rows are not cleared yet: how long to keep past shows is an open question for the owner.
