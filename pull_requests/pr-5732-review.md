---
pr: 5732
issue: 5709
branch: fix/5709-open-publica-date
title: "fix(dbt): the date in a recording's own title beats Open Publica's, and beats the day a video was posted (#5709)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: e4ffac11a845886384996027d72ffa62c51d714e
verdict: approve-with-nits
---

# PR Review: a recording's own title gives the meeting's day (#5709)

## Summary

An Open Publica meeting whose recording is a YouTube video takes the one clear date in that video's title. A YouTube video posted weeks late takes the date in its own title up to 45 days back (it was 7), or Open Publica's day when that is earlier. The Open Publica page, its list, the "Also from Open Publica" block and the town's list now read one day, from `meeting_source_map`.

## Scope of Change

- dbt: `int_openpublica_meeting__title_date` (new, PK `meeting_id`), `meeting_openpublica`, `meeting_source_map`, schemas and ODCS contracts.
- API: `openpublica_meetings.py`, `meeting_browse.py`, `meetings.py` read the shared day.
- `openpublica_nightly_build.py` builds the new table before `meeting_openpublica`.
- Docs: `openpublica.md`, `trend-measures.md`, `nightly-build-inventory.md`.

## CI Status

Every required check passed on `5aa08bfd3`. Docker and Frontend Build skipped themselves: no file of theirs changed.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### 🔵 Nits

- `openpublica_meetings.py` reads `meeting_source_map` on every query, so both tables have to be published together. Both are on the publish list already.
- 3,063 videos have a title date more than 45 days before the upload. They keep the upload day: read by hand, many are old meetings posted again or a year typed wrong.

## Neutrality and privacy

Dates only. No name, text or address is added to a served field, and no place's position is stated.

## Verification

- Rebuilt on the local warehouse and compared row by row: 642 Open Publica dates and 318 meeting days changed, all of those 318 to an earlier day; no row gone, no meeting moved to another place; 341,551 recorded meetings became 341,550 because one more copy joins its meeting.
- The rebuild passed 61 of 62 checks. One errored because `int_meeting_reference__organization` was never built on this warehouse, which this change doesn't touch.
- `tests/db/test_openpublica_dates_5709.py` (24) and the API, nightly list and contract tests: 98 passed.
- The title date against the date said at the opening of 594 meetings: 530 the same, 57 name the last meeting (its minutes), 7 agree with Open Publica and keep its date.
