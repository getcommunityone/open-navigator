---
title: Ticketmaster shows at public venues
sidebar_label: Ticketmaster shows
description: Why the site lists Ticketmaster shows only at public venues, how they are loaded, and how to take one down.
---

# Ticketmaster shows at public venues

## The rule

**The Events list shows a Ticketmaster show only when it is at a public venue that a government runs** (owner,
2026-12-18, #4556). A show at a private club, bar, hotel, racetrack or arena run as a business is never served: we are
not a business promotion site. There is no reader switch to show them all; adding one would be a new decision for the
owner.

The venue registry, `public_venue`, holds two kinds of place. Some have a known operator: they are curated in
`public_venue_seed.csv` or listed on the city's own facility pages. Others were only named in meetings, and their
confidence says the place exists, not who runs it: some are businesses (Barber Motorsports Park, a comedy club, a
hotel). So:

- **Automatic match** (`match_rule = 'name_and_place'`): the venue has a known operator, belongs to a city or town, and
  its name and city equal the Ticketmaster venue's (case, punctuation and a leading "The" ignored). If two public venues
  match one Ticketmaster venue, neither is matched.
- **Reviewed match** (`match_rule = 'reviewed'`): a person checks that a government runs the venue and adds a row to
  `dbt_project/seeds/public_venue_ticketmaster_seed.csv` (`venue_id, ticketmaster_venue_id, note`; the note says who
  runs it). This is the only way to match a venue named only in meetings, a county venue, or a public university's
  arena.
- One Ticketmaster venue is one public venue (a `unique` test).

`local_event` then takes a Ticketmaster show only when it is on the venue's latest read, has a date and a link, isn't
cancelled or postponed, and isn't already on the venue's own calendar or the city's calendar at that venue the same day.
Two more filters, in `ticketmaster_event`:

- `is_add_on`: parking passes, VIP or premium packages, suites and other add-ons Ticketmaster sells as their own event.
- `is_left_out_kind`: religious, fundraiser or political by Ticketmaster's classification or the title (worship,
  gospel, revival, benefit, gala, rally, campaign and similar). The site lists no worship services, fundraisers or events
  for a candidate, party or ballot measure ([Nonprofit law and neutrality](./nonprofit-law-and-neutrality.md)), and when
  we can't tell, we leave it out. This also drops some ordinary concerts; that is the safe side.

The dbt test `assert_ticketmaster_served_only_at_government_run_venues` fails the build if an automatic match uses a
venue with no operator or outside a city or town, or if an add-on or left-out listing is served.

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
# 1. Find Ticketmaster's id for each public venue with a known operator (skips venues searched in the last 30 days)
~/projects/open-navigator/.venv/bin/python -m ingestion.ticketmaster.discovery venues --state AL --city Tuscaloosa
# 2. Read upcoming shows, only for venues matched to a public venue
~/projects/open-navigator/.venv/bin/python -m ingestion.ticketmaster.discovery events --state AL
# 3. Rebuild
~/projects/open-navigator/.venv/bin/python -m hosting.dbt_guard -- build --select stg_ticketmaster_venue stg_ticketmaster_event public_venue_ticketmaster ticketmaster_event local_event
```

Every step takes `--dry-run`, which writes nothing; step 1 also takes `--limit`. Step 2 asks one matched venue at a
time, so it never pulls Ticketmaster's whole catalogue. A venue with more than 1,000 upcoming events is cut at
Ticketmaster's result window, and the run says so.

## Take a show down

When Ticketmaster or a venue asks, mark the show removed and rebuild:

```bash
~/projects/open-navigator/.venv/bin/python -m ingestion.ticketmaster.discovery remove <ticketmaster_event_id> --reason "asked by Ticketmaster"
```

The id goes into `bronze_ticketmaster_removed`. Later reads skip it and the mart leaves it out.

## Tables

| Table | Grain | Key |
| --- | --- | --- |
| `bronze.bronze_ticketmaster_venue` | one row per public venue searched and Ticketmaster venue it returned | `venue_id`, `ticketmaster_venue_id` |
| `bronze.bronze_ticketmaster_venue_search` | one row per public venue searched | `venue_id` |
| `bronze.bronze_ticketmaster_event` | one row per Ticketmaster event read | `ticketmaster_event_id` |
| `bronze.bronze_ticketmaster_venue_read` | one row per venue, its latest read | `ticketmaster_venue_id` |
| `bronze.bronze_ticketmaster_removed` | one row per show taken down | `ticketmaster_event_id` |
| `public_venue_ticketmaster` | one row per Ticketmaster venue matched to a public venue | md5 of both ids (`ticketmaster_venue_id` unique) |
| `ticketmaster_event` | one row per Ticketmaster event | `ticketmaster_event_id` |

Old rows are not cleared yet: how long to keep past shows is an open question for the owner.
