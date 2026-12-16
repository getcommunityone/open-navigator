---
pr: 3806
branch: feat/2297-meeting-calendar-ics
title: "feat(api): add-to-calendar .ics for an upcoming meeting"
author: claude (cloud worker 8, round 2)
reviewed_at: 2026-12-15
reviewer: claude (api-specialist read-only pass, findings verified against the code)
verdict: approve
---

# PR Review: feat(api): add-to-calendar .ics for an upcoming meeting

## Summary

Refs #2297, step 2 of `meeting-actions-and-conversions.md`. It adds `core_lib.meeting_calendar`, which builds the
`.ics` file and the Google and Outlook links, and `GET /api/meetings/{meeting_id}/calendar.ics`, plus tests and the
docs paragraph. It changes no dbt, warehouse or served column, and it isn't an owner-only merge (no paid compute,
nothing published outside the repo, no deletion, no rule change).

## Scans

- **Secrets:** none.
- **Fabricated data:** none. With no clear start time the meeting becomes an all-day entry. The end time is labelled an
  estimate. A time zone is used only when the notice names one or the whole state is in one zone. Otherwise the start
  is floating local time.
- **Personal data:** none. The route serves the meeting's body, title, venue and source link (public record). Nothing
  about the reader is read or stored.
- **Destructive changes:** none.

## Findings

The first pass found four should-fix items. All were fixed in this PR before merge and are covered by tests:

1. Times with no am/pm ("7:00") and ranges like "6:00 to 8:00 PM" were read as morning times. Now only 24-hour times
   with a two-digit hour, or times with their own am/pm, are read. Everything else becomes all-day.
2. A zone written after the time ("6:00 PM CST") was ignored. It now wins over the state's zone (`time_zone_hint`).
   Mountain time in Arizona maps to America/Phoenix.
3. Text dates in `event_meeting` were cast in SQL, where a malformed value could raise and return a 500. The date is
   now parsed in Python, and a bad or past date returns 404.
4. `event_meeting_id` above the int4 range raised a 500. The id is now capped at 2^31-1 and anything larger returns 400.

### 🔴 Blocking
None.

### 🟡 Should fix
None remaining.

## Nits
- A bare `\r` is now escaped, and CR/LF are stripped from `URL:`. This was fixed in the PR.

## Checks
- `pytest packages/core-lib/tests/test_meeting_calendar.py tests/test_api_meeting_calendar.py tests/test_api_meeting_bill_links.py`: 46 passed, 2 skipped.
- Ruff is clean on the new files.
- Not run: the route SQL against the local warehouse. It reads columns that existing routes already query (`topic_upcoming`, `event_meeting`).
