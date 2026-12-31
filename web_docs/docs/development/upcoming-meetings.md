---
title: Upcoming meetings on a place's pages
sidebar_label: Upcoming meetings
description: Where a place's "Coming up" list gets its meetings, how one meeting from two sources counts once, and how it stays current (#4571).
---

# Upcoming meetings on a place's pages

A place's "Coming up" list (`GET /api/places/{id}/upcoming-meetings`, shown on the place's Meetings tab) lists every
posted future meeting we hold for that government, whatever its topic. Before #4571 it read `topic_upcoming`, which keeps
a meeting only when it can tie it to one of our topics, so most posted meetings never showed. On 2026-12-18 we held 8,840
platform meetings in the next 60 days at 1,298 places, and the list showed 473 at 76.

Topic pages and cards still read `topic_upcoming` ([What's coming up on a topic](topic-upcoming.md)): there a meeting is
shown only with evidence that it is about the topic.

## Where the meetings come from

`gold.upcoming_meeting` (served as `public.upcoming_meeting`), one row per place, date and body:

| Source | From | Link shown |
|---|---|---|
| `platform` | A meeting platform's calendar (`platform_meeting`: CivicClerk, CivicPlus Agenda Center, Legistar, Granicus, IQM2, Municode Meetings, eScribe and the rest) | The agenda once posted, else the meeting's page on the platform |
| `agenda` | A future agenda with no platform meeting (`event_meeting_document`: SuiteOne, a government's own agendas page) | The agenda |
| `calendar` | The government's own CivicPlus website calendar (`int_city_calendar_meeting`, #5780): the board, start time, room and street address | The entry on the government's calendar |
| `livestream` | A government's scheduled YouTube livestream, filtered as `topic_upcoming` filters it (no length yet, a meeting word in the title, not a ceremony or webinar) | The livestream |

- **One meeting from two sources counts once.** Rows with the same place, date and body name (lowercased, without a
  trailing date or "meeting") are one meeting. CivicPlus Agenda Center lists files, so its rows are keyed by the file's
  own id instead (#5716): two files of one board on one day stay two, and nothing else merges with them by name. The platform row wins over an agenda, and an agenda over a livestream; the
  kept row takes the agenda link from any row of the group. An agenda a platform meeting already links is that meeting,
  whatever each calls the body. A meeting with no body or title is never merged with another.
- **A place that meets in person, with no video, is listed from its own calendar (#5780).** Mountain Brook, Alabama
  stopped streaming its meetings in early 2026 and showed nothing here; its calendar gives every meeting's time and room.
  When a platform or agenda row already has the meeting (same place, date and body name), that row stays and takes the
  calendar's time and place where it has none. On a day that source has a file with no board named, a calendar meeting it
  doesn't match is left out, because the two may be one meeting.
- **A posted agenda that names a calendar meeting's board is that meeting (#5889).** Same place, same day, and the file's
  title holds the calendar's board name as whole words: "Planning Commission Meeting Materials 20270104" is Mountain Brook's
  "Planning Commission", 5:30 PM. The row keeps the calendar's name, time and place and takes the file's agenda link and
  items. With two boards on a day each file goes to its own, and a meeting takes one file. A work session, workshop, special
  meeting, committee or year's schedule is not taken for the board's regular meeting, and a one-word board name must be the whole title. A
  file that names no board is not guessed: it stays its own row.
- **A livestream on a day the place already has a posted meeting** is taken to be that meeting and left out.
- **Only real dates.** From the build day to a year ahead; a calendar row dated 2126 is a typo, not a plan.
- **No time when the source gives none.** CivicClerk's public calendar gives a date and a venue but no start time, so
  "Add to calendar" makes an all-day entry. Nothing is guessed.
- **Cancelled meetings are excluded (#5293).** CivicClerk carries `isCanceled` into `raw` when the platform marks an
  event cancelled via flag, status, title, or notice (`CANCELLED`/`CANCELED`). `upcoming_meeting` and
  `place_platform_meeting` exclude rows marked `is_canceled` or whose title says the meeting is off
  (`canceled_meeting_title_regex`, #5716): "canceled" or "cancelled", or "cancellation" written as a notice
  ("Cancellation - City Council", "Notice of Cancellation"). A meeting about a cancellation ("Requests for Cancellation
  of Taxes", "subject to cancellation") stays. Past
  platform events with no agenda, minutes, or video remain excluded from `place_platform_meeting` (never shown as held).
- **Unsafe text is never listed** or put in a calendar entry (`api/content_safety.py`).
- **An empty list means we hold none**, not that none are planned.

## What a meeting will be about

Every list of coming meetings (the home page's "Next public meetings", a town's "Coming up" and the Meetings page) says the
same thing about a meeting, from the same three columns (#5889):

| What we hold | What the reader sees |
|---|---|
| The agenda, with items we could pick (`agenda_items`) | "On the agenda" and at most two items, then "View the agenda" |
| The agenda, with none we could pick | The link only |
| No agenda, and the board's last meeting has items (`last_meeting_date`, `last_meeting_items`) | "No agenda on file yet", then "At its last meeting, Dec 14:" and at most two items, lighter |
| No agenda, nothing from the last meeting | "No agenda on file yet" |

A canceled meeting gets none of these. For the country or a state, the home page takes meetings in the next two weeks that
have items first.

- **The items are the agenda's own words,** picked by rules (`scrapers.platforms.agenda_items`, #5814), with no AI: never
  procedure, a person's name or a home address. The API checks each one again for unsafe text, names and addresses.
- **A name is told by its shape, not by a list of first names** (`core_lib.privacy.name_shapes`). An agenda says "agreement for
  Jane Roe", "Purchasing Manager, Jane Roe", "85 Mill Road – Jane Roe –" or "(Jane)", with names no list holds. The rule looks
  for capitalised words we never write in lower case and at where they stand. It is strict on purpose, so it also leaves out
  some firms and places. A name in brackets at the end ("Utility rate change (Roe)") comes off and the item stays.
- **A house number stays only when the words beside it say it is a business or a public place.** "All business not reasonably
  anticipated" at the end of a notice says nothing about the address before it.
- **One packet filed under several committees gives its items to none of them.** Mount Pleasant, South Carolina posts one packet
  as seven committees' agendas, and the items picked are the first committee's. When two files of a place and day have the same
  items under boards with different names, neither shows them; a file for "Committees of Council" is the packet, and keeps them.
- **The last meeting is the same board's, at the same place, no more than 120 days before.** "Regular City Council", "City
  Council Special" and "City Council Meeting - 3rd Tuesday" are one board; a work session or a committee is not. It is given only on the board's
  next meeting, as the one after it has another meeting in between. If that last meeting has no items we could pick, nothing
  older stands in for it.
- **"No agenda on file yet" means we hold no agenda link.** The place may have posted one since we last looked.

### How good the items are

Most of what a reader sees comes from the last meeting, not the coming one, so each group is checked by itself. For rules
version 7, an agent read 40 meetings of the next 14 days drawn at random from each group, as shown (the first two items):

| Group | Meetings in the next 14 days | Clear and right |
|---|---|---|
| The board's last meeting | 954 | 37 of 40 |
| The posted agenda | 415 | 36 of 40 |

The misses were a heading with nothing under it, a standing sentence about the board, a line cut before it said anything, the
same item said twice and a scan with wrong letters. Three small rules were added after that reading. Under version 6 the
last-meeting group had 34 of 40, below the bar of 36.

No person's name was found in the 3,176 different items the table holds, by reading every word in them that could be a
name. A rule can still miss one: a name made only of ordinary words is not told from the words.

**A home address goes, the request stays (rules version 9).** An item that ends in a home address is shown up to the address:
"Amended development plan for the townhome project approved on July 6, 2026 zoned Res-F" for Mountain Brook's Planning
Commission of 4 January 2027. The address, and anything after it, is left off. An item that opens with its address, or
breaks off without it, is still left out whole. So is one that gives a home's lot number, or names the person or agent
asking. On the 2,378 agendas of the next 14 days this added 31 items, and 423 agendas have items instead of 411. A rezoning or
a site plan now comes before a routine resolution. All 31 were read: no private person's name and no home
address. The two samples in the table are from version 7 and were not drawn again.

Stricter rules pick from fewer agendas: 18,168 of the 52,170 read (35%).

On 2026-12-31 the next 14 days had 7,658 meetings at 2,222 places: 415 show their agenda's items, 1,968 only the agenda
link, 953 the board's last meeting, and 4,322 "No agenda on file yet" alone. Before, none said what it was about.

## How it stays current

`upcoming_meeting` is in the nightly `nightly_safe` selection, so a meeting that has passed drops off and the API shows
only `meeting_date >= today` in between. So is `platform_meeting` (#4589), built just before it.

The meeting platforms are read every night by
[`platform-nightly`](meeting-platform-readers.md#the-nightly-read-5725) (#5725), which then rebuilds `platform_meeting`
and `upcoming_meeting`, so what it reads appears the same morning. What another reader saves, such as the own-site reader
(#4572), appears after the next nightly rebuild. `event_meeting_document` is
still tagged `protected_after_drop` (#1825) and is not rebuilt nightly, so an agenda that only it holds (SuiteOne, a few
own-site agendas) appears after it is next rebuilt; #4523 covers it.

## Where it isn't published yet

Production reads Lakebase. Until `upcoming_meeting` is published there, the place route falls back to `topic_upcoming`
(the list as it was before #4571). Until its #5889 columns
are, the lists come back without items. "Add to calendar" for a place-list id answers 404 rather than failing.

## Add to calendar

`GET /api/meetings/{id}/calendar.ics` takes an `upcoming_meeting_id` as well as a `topic_upcoming_id` or an
`event_meeting_id`. Both upcoming ids are md5 hex; a 32-hex id `topic_upcoming` doesn't hold is looked up in
`upcoming_meeting`.
