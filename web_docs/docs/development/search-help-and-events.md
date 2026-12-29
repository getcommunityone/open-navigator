---
sidebar_position: 36
title: Public help and events in search
description: How search finds shelters, food, health care and upcoming events, starts on the page's topic and place, and never shows an address a shelter keeps private.
---

# Public help and events in search

Issue: [#5252](https://github.com/getcommunityone/open-navigator/issues/5252), step 4 of the new layout. Taken off
`/search` on 25 December 2026 (#5360) and put back on the saved 5206 page by [#5376](https://github.com/getcommunityone/open-navigator/issues/5376).

## In short

- **Search starts where you are.** From a topic's page, picking Meetings or Decisions in the header's box with no words typed
  starts on that topic and the page's place. From a town page it
  starts on that town. Each is a chip you can take off.
- **Two more kinds of result**, each with its own tab, count and filter: **Public help** and **Events**.
- **A shelter that keeps its location private stays private.** We find it by name, service and city, and show its phone.

## Where the results come from

| Result | Table | One result per | What words match |
|---|---|---|---|
| Public help | `public.homeless_resource` | listing | its name and its services |
| Events | `public.local_event` | event, on its next date | its title and its host |

Both follow the page's place, topic, cause and county. Events also follow the date range; an event that runs for days is in
the range when any of its days is. Public help has no date, so a date range leaves it out, as with every undated type.

The list and its count come from the same SQL (`api/routes/search_help_events.py`), and `GET /api/events` keeps the same
rows, so the numbers match.

## Private addresses

`help_sql` never matches on an address. It reads one only when `location_withheld` is false; an unknown flag counts as
private. It doesn't read the directory's free text, which could name the street. The card checks the flag again.

## Unsafe listings

`api/content_safety.py` holds one word list for adult, violent and scam listings. A listing that matches is left out of
the results, the events list and both counts. It works on words alone, so a listing that hides what it is can pass.

## Titles are not links

We hold no page for one listing, so its title is plain words. Under it are links that say what they open: the event
listing, tickets, the website, the source, and our own page for the town's events or help.

## Limits

- Neither table has a text index. Each holds few enough rows to read whole, but a much larger directory would need one.
- Only what the directories and calendars list can be found. No result doesn't mean there is no help or event nearby.
