---
title: Write, call or attend - meeting actions and conversion events
description: Design for #2297 - the three actions offered for every meeting and topic (write a letter, make a call, attend), the MCP tools and site buttons that offer them, the conversion events and funnel that count them, and the privacy rules they keep.
sidebar_label: Meeting actions and conversions
---

# Write, call or attend: meeting actions and conversion events

Design for [#2297](https://github.com/getcommunityone/open-navigator/issues/2297) (priority: top, owner 2026-12-07),
part of the agentic help tools epic (#2294). The owner's goal: *ideally every visit drives a conversion.* This page
comes before the code, as the issue asks. Each section below is one pull request, in the order listed under
[Order of work](#order-of-work).

## What the reader gets

On every meeting page, upcoming-meeting card and topic story, three buttons: **Write**, **Call**, **Attend**. The same
three actions are MCP tools, so an assistant can offer them too. Each action only helps the person act. The site and
the server never send, call or submit anything for them (AGENTS.md, "Contact").

| Action | What the person gets | What they do themselves |
|---|---|---|
| Write a letter | A short draft about the agenda item, in their own words (their stance and points, when given), addressed to the right official or body, with the official's name, title and official email or mailing address, and a link to the agenda item | Edit, copy and send it from their own email |
| Make a call | The official office phone and a three-line script (who they are, which item, what they ask) | Call |
| Attend the meeting | Date and time with time zone, the place, a directions link to the venue, how to give public comment and the sign-up deadline when the source gives them, and an `.ics` file plus Google and Outlook "add to calendar" links | Go, or add it to their calendar |

**A town's next meetings (#4400).** The Meetings tab of every town (`/jurisdiction/<id>/meetings`) starts with "Coming up
in [town]": up to 10 posted meetings and hearings from `public.topic_upcoming`, soonest first, one line per meeting
(`GET /api/places/{jurisdiction_id}/upcoming-meetings`). Two sources posting the same body's meeting on the same day
count as one. Each has Add to calendar and Send to someone (the same buttons as a topic card, firing the same
`add_to_calendar` events) and a link to the notice. A meeting whose title says "Canceled" is marked and has no calendar
button. A town with none on record says "No upcoming meetings on our records for [town]."

A meeting with no known place, time or contact says so in plain words and offers only the actions that remain
possible. For example, with no official contact there is no Write or Call. Only Attend shows, with "We don't have an
official contact for this body yet." Nothing is filled in (CLAUDE.md, "No Fabricated Data").

## Where each fact comes from

Every value an action returns is a real served value with its source. If a value is missing, the action says so.

| Fact | Served from | Note |
|---|---|---|
| Upcoming meeting: date, time, title, body, place, source link | `public.topic_upcoming` (`item_date`, `item_time`, `title`, `body_name`, `location`, `source_url`, `source_label`) | `location` is "where it is held, when the source says"; often null |
| Past meeting: date, body, place, video | `public.event_meeting` | Attend only for a meeting still to come |
| Time zone | The meeting's state and place (`jurisdictions`) | With no time, the calendar entry is all-day (see the `.ics` rules below) |
| Recipient for Write and Call | `public.contact_official`, current officials only (`is_current`), with `email` plus `email_source_url`, `phone`, `title`, `office` | Only official contacts. Never a person found any other way |
| Public comment rules and sign-up deadline | The meeting's own agenda or notice, when a source carries them | No served column holds these yet. Until one does, Attend says "Check the agenda for how to comment" and links `source_url` |

## The MCP tools

Added to `packages/mcp-server/src/navigator_mcp/tools.py`, next to `get_meeting` and `list_recent_meetings`. They
read the public API only. The per-IP rate limits of #2280 (`core_lib.http.ratelimit`) apply to them as to every tool.
The names follow the issue. The owner confirms them by merging this page.

- `draft_letter(meeting_id | topic, place, stance?, points?)` returns `{letter, recipient {name, title, email |
  mailing_address, source_url}, item {title, date, url}, notes[]}`. The draft is built from a template plus the item's
  own title and the person's stance and points. It is not stored. The recipient is chosen only from `contact_official`
  for the meeting's body or place; with none, `recipient` is null and `notes` says why.
- `call_script(meeting_id | topic, place)` returns `{phone, recipient {name, title, source_url}, script, item}`, or
  `phone: null` with a note.
- `attend_meeting(meeting_id)` returns `{starts_at, time_zone, all_day, location, directions_url, comment {how,
  deadline} | null, ics_url, google_calendar_url, outlook_calendar_url, source_url}`.

The directions link is a maps search URL for the venue text in `location`. It is never built from the person's own
address.

## The calendar file

`GET /api/meetings/{meeting_id}/calendar.ics`, `text/calendar`, one `VEVENT`:

- **With a date and a time:** `DTSTART;TZID=<zone>` from the place's time zone. `DTEND` is two hours later, because the
  source gives no end time, and the description says the end time is an estimate.
- **With a date only:** an all-day event (`DTSTART;VALUE=DATE`), never a made-up time.
- `SUMMARY` is the body and title, `LOCATION` is `location` when known, and `URL` is the meeting's source page. `UID`
  is `meeting-<meeting_id>@open-navigator`, so adding it twice updates the same entry.
- The Google and Outlook links carry the same fields as query parameters.

Tests: time zones (including a date across a DST change), the all-day fallback, and a missing `location`.

**Built (step 2, 2026-12-15).** `core_lib.meeting_calendar` builds the file and the two links;
`api/routes/meeting_calendar.py` serves it. What the code settled:

- **Which id.** `meeting_id` is a `topic_upcoming_id` (32 hex characters: the upcoming meeting, hearing or event on a
  topic page or card) or an `event_meeting_id` (digits: a meeting page; those have a date but no time or venue, so they
  are all-day). A meeting that has already happened, a deadline or bill action (nothing to attend), or an unknown id
  answers 404.
- **Which time zone.** A zone the notice writes after its time ("6:00 PM CST", "7 p.m. Eastern") wins. Otherwise,
  since no served column holds a place's time zone, it comes from the state, and only for a state wholly in one zone. In a state split across zones (AK, AZ for the Navajo Nation, FL, ID, IN, KS, KY, MI, NE, NV, ND,
  OR, SD, TN, TX) the start is written as floating local time: calendars show it at the clock time the notice gave,
  which is right for anyone who lives there, and nothing is shifted to a guessed zone. With a zone, the file carries a
  `VTIMEZONE` built from the zone's real changes that year, as RFC 5545 requires.
- **Which times are read.** Only a clear start time (`6:00 PM`, `6 p.m.`, `18:30`, `09:00`, `noon`). Anything else
  makes an all-day entry: `TBD`, a phrase, a bare `7:00` or `10:00` with no am/pm, or a range whose start has no am/pm
  of its own (`6:00 to 8:00 PM`).

**Built (step 4, 2026-12-23).** `packages/mcp-server/src/navigator_mcp/conversions.py`; tests in
`packages/mcp-server/tests/test_conversions.py`. What the code settled:

- **Arguments.** `draft_letter(place, meeting_id?, topic?, stance?, points?)` and `call_script(place, meeting_id?,
  topic?)` need `place` plus a `meeting_id` or a `topic`; `attend_meeting(meeting_id)` needs only the id. `meeting_id`
  is a `topic_upcoming_id` (32 hex) or an `event_meeting_id` (digits).
- **Recipient.** Only from `/api/officials/contacts` (current officials with an official contact): the first with an
  email for a letter, the first with a phone for a call. With none, `recipient` is null and `notes` says so. The
  mailing address is always null, because no served column holds one yet.
- **Attend.** Reads the API's own `calendar.ics` (so it has one source of truth with the site) and returns its date,
  time, zone, location and URL, a directions link built from the venue text, and the `.ics`, Google and Outlook links.
  `comment` is null: no served column holds public-comment rules or a deadline, so the notes send the reader to the
  agenda.
- **Events.** Each tool sends one `surface: mcp` event (`letter.drafted`, `call.script_viewed`, `attend.opened`) with
  the closed attribute list only, through `NavigatorAPI.post_event`. It sends and forgets, never raises and never
  retries. A test asserts no letter text, stance, name, email or phone appears in any event.

## Conversion events

One event per action step, named `conversion.<action>.<step>`:

| Action | Steps |
|---|---|
| `letter` | `opened`, `drafted`, `copied`, `mailto_opened` |
| `call` | `opened`, `script_viewed`, `number_opened` |
| `attend` | `opened`, `directions_opened`, `calendar_added` (with `calendar` = `ics` \| `google` \| `outlook`) |

**Attributes (the whole list):** `action`, `step`, `surface` (`site` \| `mcp`), `topic_slug`, `state_code`,
`jurisdiction_id`, `meeting_id` (a public record), and `calendar` on `calendar_added`. Never a name, email, phone,
address, IP, user agent, session or user id, the letter text, the stance, or the person's location (AGENTS.md, "Our
users' data"). A test asserts that an event carries no other keys.

**How they are counted.** OpenTelemetry span events are the trace record: the web app adds them through
`web_app/src/instrumentation.ts`, and the MCP server through its tracer. But the browser exporter runs only when a
collector endpoint is configured, and the traces aren't kept in the warehouse, so they can't feed a dbt mart. The
counts therefore also go to a first-party, identity-free endpoint:

- `POST /api/conversion-events` with `{action, step, surface, topic_slug?, state_code?, jurisdiction_id?,
  meeting_id?, calendar?}`. The API validates every value against the lists above. It adds no IP or headers to what it
  stores, and answers 204. The rate limits of #2280 apply.
- It appends to `bronze.bronze_conversion_event` (`event_date date`, the attributes above, `received_at` truncated to
  the hour). There is one row per event and no identity column. The MCP server records its events with the same call.

The owner decides the exact sink when this page is merged. The endpoint above is the recommendation, because it keeps
the rule "events carry no identity" in one validated place.

**Decision (owner, 2026-12-15):** the sink is the endpoint above, `POST /api/conversion-events` writing to
`bronze.bronze_conversion_event`, with no identity.

**Built (step 3, 2026-12-15).** `api/routes/conversion_events.py`; tests in `tests/test_api_conversion_events.py`.
What the code settled:

- **A closed body.** The request model forbids any key not in the attribute list, so a body that carries a name,
  email, phone, address, location, the letter text or the stance is refused with 422 and nothing is stored. A test
  asserts the model's fields are exactly the list above.
- **Checked values.** `step` must be a step of its `action`; `calendar` is required on `attend.calendar_added` and
  refused on every other step; `state_code` is two capital letters; `topic_slug` is a lowercase slug of up to 60
  characters; `jurisdiction_id` is a lowercase slug ending in `_` and the Census GEOID digits (`tuscaloosa_0177256`);
  `meeting_id` is a `topic_upcoming_id` (32 hex) or an `event_meeting_id` (digits), as the calendar route takes. These
  are shape checks, not lookups against the topic and place lists; step 6 counts only values that join to a real topic
  and place.
- **The table.** `bronze.bronze_conversion_event` is created on the first write of each API process (once, not per
  event): `bronze_conversion_event_id uuid` (primary
  key, random, so ids don't put events in order), `event_date`, the attributes, and `received_at` truncated to the
  hour (UTC). Nothing from the request's headers is stored.
- **Answers.** 204 when stored, 422 for a bad body, 503 when the database or the bronze schema isn't reachable (the
  client sends and forgets, so a 503 never blocks the reader). Rate limit: 30 a minute per IP, burst 10.

## The funnel

visit → meeting or topic viewed → action `opened` → action completed (`letter.copied` or `letter.mailto_opened`,
`call.number_opened`, `attend.calendar_added` or `attend.directions_opened`).

`conversion_event_daily` (dbt mart, in `public`):

- **Grain:** one row per day × action × step × surface × topic × state.
- **Columns:** `event_date date`, `action`, `step`, `surface`, `topic_slug`, `state_code`, `state`, `jurisdiction_id`
  (null when the event had none), `event_count integer`.
- **Primary key:** `conversion_event_daily_id`, the md5 of the grain columns. **Foreign key:** `jurisdiction_id` →
  `jurisdictions`.
- Counts only. The visit and "viewed" steps come from the page views the app already counts, where they exist; a step
  with no source shows as unavailable, never as zero.

The funnel chart reads the mart through an admin route and shows real counts or an empty state, never sample numbers
(CLAUDE.md). It goes in a `ChartFrame` with a takeaway title and a legend. **Open question for the owner:** the issue
places the chart on "the admin analytics page". Admin pages now belong in agile-navigator (#3248), but it cannot read
this warehouse, and the old `/analytics` page here is retired (it redirects to the Data Explorer, #4211). The choice is a route under `/admin` here, under the
#3473 exception (it reads `open_navigator`), or a mirror of the mart that agile-navigator can read.

**Decision (owner, 2026-12-15):** mirror. `conversion_event_daily` is mirrored to a table agile-navigator can read,
and the funnel chart is an admin page in agile-navigator (#3248), not a route under `/admin` here.

## Privacy rules these features keep

- Officials are contacted only by the person, at official addresses. The server never sends, calls or submits for
  anyone.
- A drafted letter is never stored or logged, and neither are its stance or points.
- A looked-up address is used for directions and not kept. Directions point to the public meeting venue, never to a
  person.
- Events carry no identity (the list above is closed), and `received_at` is truncated to the hour.
- Write and Call use current officials' official contacts only, never a staff member's personal details or a private
  resident (AGENTS.md, "Public role or private person").

## Order of work

Each step is its own pull request under #2297 (`Refs #2297`). The last one closes it.

1. This page.
2. The `.ics` builder and `GET /api/meetings/{meeting_id}/calendar.ics`, with its tests.
3. `POST /api/conversion-events`, `bronze_conversion_event`, and the no-identity test.
4. The three MCP tools, with the official-contacts-only test.
5. Write, Call and Attend on the meeting page, upcoming-meeting cards and topic stories, sending the events.
6. `conversion_event_daily` here, and its mirror plus the funnel page in agile-navigator (decided 2026-12-15, above).
   - 6a (done): the `conversion_event_daily` dbt model, its `bronze_conversion_event` source and its contract. Build it
     once rows exist (`dbt run --select conversion_event_daily`).
   - 6b (open): the mirror table and the funnel page, both in agile-navigator.
