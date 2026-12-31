---
pr: 5792
branch: feat/5780-civicplus-calendars
title: "feat(venues): CivicPlus calendars give in-person meetings their time and place, and city events (#5780)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude-code
head_sha: 17f065e7f
verdict: approve-with-nits
---

# PR Review: feat(venues): CivicPlus calendars give in-person meetings their time and place, and city events (#5780)

## Summary

Reads the calendar on a government's own CivicPlus site, three months ahead, and gives `upcoming_meeting` the time, room
and address of meetings that have no video. City events go to `city_event`. Read in full by the agent that wrote it; no
second reviewer.

## Scope of Change

- `scrapers/venues/civicplus_calendar.py`: the reader, its rules and its CLI.
- `address_text` on `bronze.bronze_city_event`, added by a macro and never removed.
- `int_city_event_calendar`, `int_city_calendar_meeting`, and source `calendar` in `upcoming_meeting`.
- Tests, contracts, `city-event-calendars.md` and `upcoming-meetings.md`.

## Rules checked

- **Content safety:** titles not for a general audience are left out of `city_event`; a unit test proves it. A real one (a
  burlesque class on a city's calendar) was found in the spot check and is gone.
- **Neutrality:** anything about ballots, elections or voting is left out of events.
- **Scraping:** `PoliteClient`: robots.txt, one request a host, named as `open-navigator`, stops at 403, 429 or a bot check.
  Three requests a site. A run stops by itself when 10 of the last 50 sites answer 429.
- **No fabricated data:** "All Day" gives no time. An address is kept only when the entry has a street.
- **One meeting, one row:** a calendar entry never doubles a meeting the agenda platform already lists; tested on a private
  Postgres.

## Tests

- 43 reader tests, 147 related tests, 152 macro and unit-input tests and 12 database tests passed. `dbt build` of the
  changed models: 54 passed. Required checks are green.
- Real sites: of the 100 largest, 91 had entries, 9 were empty and none refused. In the full run, CivicPlus's shared servers
  began answering 429 after about 600 sites; it was stopped by hand near 1,100 of 1,995 and the brake was added.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- When a calendar that had entries is later empty, its old rows stay the newest we hold until their dates pass.
- Two Massachusetts towns' calendars (Milton, Longmeadow) are on record only for their school districts, so the towns' own
  boards aren't listed yet.
- What counts as a meeting is decided by words in the title, so an unusual name can be missed.

## Verdict

**approve-with-nits**
