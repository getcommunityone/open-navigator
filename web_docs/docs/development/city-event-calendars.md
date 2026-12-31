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
(`last_read_at`) and how many served (kept) dated events the latest read lists (`events_listed`).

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
~/projects/open-navigator/.venv/bin/python -m hosting.dbt_guard -- build --select city_event_calendar_seed stg_city_event int_city_event_calendar int_city_calendar_meeting city_event city_event_calendar local_event upcoming_meeting
```

## The calendar widget: what is kept and dropped (#4426)

The page also embeds a calendar widget (Elementor "Event Calendar", a Google Calendar export) whose entries sit as JSON in
the same page, about 700 of them. They are read from the **same single fetch**, with no request per entry, when the
calendar's `read_method` is `cards+widget`. The widget appears twice on the page (grid and list); an entry is counted once
(`google_event_id`, start, end). An all-day entry's end is exclusive in Google Calendar, so the last day is the day before;
`source_event_key` is `<google_event_id>:<start date>`.

Every entry lands in `bronze.bronze_city_event` with `kept boolean` and `drop_reason text`, so nothing is lost and a rule can
be changed later. `city_event` (and so `local_event`) reads only `kept` rows. The rules use the entry's own title,
description and place, in this order, and no model:

| `drop_reason` | Dropped when |
| --- | --- |
| `closure_or_cancellation` | the title says closed, cancelled, postponed, weather, delayed, rescheduled |
| `reservation_or_rental` | the title says reserved, reservation, rental, private event, staff only, setup, maintenance |
| `religious_service` | a worship service or class: the title says worship, church, prayer, Bible, sermon and so on, or the description says it is hosted by a church, ministry, mosque, synagogue or temple (AGENTS.md "Nonprofit and neutral") |
| `political_event` | the title or description names a candidate, campaign, ballot measure, referendum, election or a political party |
| `recurrence_beyond_horizon` | a title that repeats five times or more falls more than a year after the fetch: the calendar expands the weekly market ten years ahead, and that is a rule, not a schedule |
| `unclassified` | none of the above, and nothing in the entry names a public kind of event (festival, concert, market, parade, race, ribbon cutting, free or open to the public, tickets, and so on) |
| `no_date` | no readable start date |

What is left is kept: the Saturday and Tuesday farmers markets and Live at the Plaza on the dates the widget gives, concerts,
parades, races and city events. The time of day is the "Show Time" or the first printed range ("6:00pm-8:00pm", "7am until
noon"); when the text prints none, the time stays empty. `location_text` is the place the entry prints. Each run logs the
widget's kept count and the dropped count by reason. A card and a widget entry for one title and day are one `city_event`
(the card wins, it carries the link).

A new city's widget needs its own check of the dropped entries before its `read_method` is switched to `cards+widget`.

## CivicPlus government calendars (#5780)

Many governments run their website on CivicPlus, and each such site has a calendar at `/calendar.aspx`. It holds public
meetings (board, start time, room, street address) as well as city events. We read it for the 1,993 governments with a
CivicPlus Agenda Center on record.

```bash
python -m scrapers.venues.civicplus_calendar --jurisdiction-id mountain_brook_0151696 --show   # reads, saves nothing
python -m scrapers.venues.civicplus_calendar --apply                                           # every site, largest first
```

- **One request a month.** `/calendar.aspx?view=list&year=2027&month=1` gives the whole month with every entry's details,
  so no entry is opened on its own. We read this month and the next two. `PoliteClient` reads robots.txt, waits at least 2
  seconds between requests (many of these sites ask for more) and stops at a 403, 429 or bot check. The iCalendar feed,
  which robots.txt disallows, is never asked.
- **Speed and the brake:** these sites share CivicPlus's servers. At 30 sites at once (2026-12-30) the first 600 went
  well, then one site after another answered "too many requests" (429), and we stopped by hand after about 1,100 of 1,995.
  So a run now asks 8 sites at once, and stops by itself when 10 of the last 50 sites answer 429. A site read in the last
  6 days is skipped, so the next run carries on where this one stopped. Leave it for another day; don't start it again
  the same day.
- **What an entry gives:** title, day, start time, place and street address, as printed. "All Day" gives no time. Every entry
  carries the city and ZIP by default, so only one with a street counts as an address.
- **Meetings** of the government's own bodies have `drop_reason = 'public_meeting'`. They are not events: they go to
  [Upcoming meetings](./upcoming-meetings.md). Another group's board on the city's calendar (the chamber of commerce, a
  veterans' post, the school board on a city's site) has `other_organization` and is listed nowhere.
- **A school district on its town's website** lists only the school board's own meetings (a title with "school" or
  "education"). The town lists every board.
- **Left out of `city_event` by title:** anything not for a general audience (`not_for_a_general_audience_regex`), and
  notices such as trash or tree collection, a closed office or the holiday itself (`not_a_city_event_regex`).
- **Events** go through the rules in the table on this page, plus two for county calendars: anything about voting is
  `political_event`, and holidays, court dockets, staff courses and road closures are `unclassified`.
- **Rows** are in `bronze.bronze_city_event`, `city_calendar_id = 'civicplus:<jurisdiction_id>'`. Reading an unchanged entry
  again renews its row. An entry gone from the newest read has left the calendar, and is not listed.

Build: `stg_city_event int_city_event_calendar int_city_calendar_meeting city_event city_event_calendar local_event upcoming_meeting`.
