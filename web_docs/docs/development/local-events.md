---
title: Local events
sidebar_label: Local events
description: The table behind the Events tab and the events page, where its events come from, and what it leaves out.
---

# Local events

Issue [#4223](https://github.com/getcommunityone/open-navigator/issues/4223); the sources still to come are in
[#4329](https://github.com/getcommunityone/open-navigator/issues/4329). A town's Events tab, the Events block on its front
page and `/events` all read one table, `local_event`.

## The table

`local_event` (dbt, `gold`, published to `public`) has one row per host, date and title.

| Column | Meaning |
|---|---|
| `local_event_id` | Primary key: an md5 of the host kind and the source table's own key. |
| `host_kind`, `host_name` | `venue`, `ticketmaster`, `nonprofit` or `city`, and its name. |
| `master_org_id` | The nonprofit, a foreign key to `mdm_organization`. Null for a venue or a city. |
| `jurisdiction_id`, `state_code`, `state` | The city or town, a foreign key to `jurisdictions`. Null when a nonprofit's city matches none we know. |
| `title`, `event_date`, `start_time`, `location` | As the host prints them. A missing time or place stays empty. |
| `event_end_date` | The last day of a multi-day event the host prints as a range (Holidays on the Plaza, Nov 23 to Jan 3). Null for a one-day event; `event_date` is the first day. |
| `date_inferred` | True when the host printed no year and the loader worked it out. The page says so. |
| `ticket_url`, `source_url`, `fetched_at` | The ticket link (stored, never fetched), the host's own page, and when it was last read. |

Today it combines four tables:

- `venue_event`: shows at public venues ([Venue event calendars](./venue-event-calendars.md)). A show that dropped off the
  venue's calendar is left out.
- `ticketmaster_event`: shows Ticketmaster lists at a public venue a government runs and a person reviewed, `host_kind = ticketmaster`
  ([Ticketmaster shows at public venues](./ticketmaster-events.md)). Never a show at a business, an add-on such as
  parking, anything outside Music, Sports, Arts & Theatre or Film, or a religious, fundraiser or political listing. On
  a day the venue's or the city's calendar lists an event at that venue, that calendar is served instead.
- `city_event`: a city's own events page ([City event calendars](./city-event-calendars.md)), `host_kind = city`. A show
  that card-links to a public venue and is on that venue's own calendar the same day is served once, from the venue.
- `organization_event`: events nonprofits publish on their own sites
  ([Upcoming events of nonprofits](./organization-events.md)).

To add a source, add a block to `dbt_project/models/marts/local_event.sql` and its `host_kind` to the accepted values. The
API and the pages need no change beyond the new kind.

## What it leaves out

- **Public meetings.** They stay under Meetings.
- **Religious hosts** (NTEE codes starting with X). The site lists no worship services, classes or fundraisers, and a title
  alone can't rule those out ([Nonprofit law and neutrality](./nonprofit-law-and-neutrality.md)).
- **Anything we'd have to guess.** With no events for a place, the page says we have none yet. It shows no example.

## How the list looks

Since [#4387](https://github.com/getcommunityone/open-navigator/issues/4387), each event is a row, from the owner's mock-up
(`web_app/src/components/place/LocalEventList.tsx`): a date block (month, day, weekday), a badge for its kind and its time,
the title, where it is, and on the right `Tickets ↗` (only when the host gives a ticket link) and `+ Calendar`. Below 560
pixels the buttons go under the words.

- **Its kind is our best guess** from the event's own words (`eventCategory()` in `web_app/src/utils/eventCalendar.ts`). Hosts
  don't tell us the kind, so the rules read the title, then the host: Civic (council meetings, public hearings), Festival,
  Sports (golf, races, games), Concert (concert and music words, and a music venue's own calendar). Anything else a
  nonprofit puts on is Community, and the rest is a plain Event. The page says the kind is a guess.
- **Scope** ([#4565](https://github.com/getcommunityone/open-navigator/issues/4565)): `/events?state=&city=` shows that
  place. With neither, it opens on the reader's saved place, and the heading names it ("Events · Testville, AL") with a
  "See events everywhere" link to `/events?scope=all`. Every place reads "Events · Every place we read calendars for", and
  the count line names the states the events come from when the whole list is on the page.
- **Pills** above the list (`All events` and each kind present) narrow it in the page, on the Events tab and `/events`. A kind
  no event has gets no pill, and with only one kind there are no pills. The town front page shows rows without pills.
- **Add to calendar** works in the browser; nothing is sent to us. Google Calendar opens with the event filled in, and
  Apple or Outlook gets a `.ics` file. The time is the host's own local time with no time zone, so a calendar files it in the
  reader's zone: right for anyone in the same town, and we never invent a zone. The host lists no end time, so the entry is
  one hour long and its notes say so. With no start time it is an all-day entry.
- The menu closes on Escape or a click outside. Escape there closes only the menu, not the page.

## The API

| Address | Returns |
|---|---|
| `GET /api/places/{jurisdiction_id}/events` | One place's events dated today or later, soonest first |
| `GET /api/events?state=&city=&kind=` | The same for a town, a state or everywhere. An unknown city returns nothing; it never falls back to the state |

### Coverage gaps (#5094)

On the town front page and home page, the **Local events** pill is shown only when a place has at least one upcoming
event (never `0`), and **Coming up in [Place]** is labeled **Public meetings** so readers can tell the two apart.

When `GET /api/places/{jurisdiction_id}/events` returns `total == 0` for a known place, it best-effort upserts a
deduplicated, privacy-safe row into `bronze.local_event_coverage_gap` (one row per `jurisdiction_id`, incrementing
`hit_count` and updating `last_seen_at`, with no IP, headers, user agent, or session data) and emits span attributes
`local_events.empty` and `local_events.coverage_gap_recorded`. Failures to write the gap row are logged and never break
the response.

A repeating event is listed once (#4426). Rows with the same title from the same host in the same place are one series:
the list shows its next date, and `more_dates` counts its later dates ("and 52 more dates" on the row). The days inside a
run the host prints as a range (Holidays on the Plaza) belong to that run and are not counted. `total` counts events after
this, so Tuscaloosa's 166 calendar rows read as 11 events on 2026-12-17. A featured card and the calendar's entry for the
same day are one event even when the card puts the city's name in front ("Tuscaloosa Mayor's Cup 5K for Pre-K").

## Build it

```bash
~/projects/open-navigator/.venv/bin/python -m hosting.dbt_guard -- build --select local_event
```
