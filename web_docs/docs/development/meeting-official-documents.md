---
title: Agendas and minutes on meeting pages
description: Which official files a meeting page shows, how a file is tied to a recording, how sure we are, and what is left out.
---

# Agendas and minutes on meeting pages

Every meeting page shows the government's own agenda and minutes for that meeting, near the video (#5714). Before this,
535,333 files from 4,993 places were in our record and 817 of them could be reached from a meeting page.

## What a reader sees

- **Agenda and minutes**: a button for each file of this meeting. A PDF opens on our page; a Word file or a web page
  opens where the government publishes it.
- **Other files from [town] that day**: files of the same place and date that we can't tie to this meeting. They are kept
  apart, folded, and say that we can't tell which meeting they belong to.
- With no file, the page says "We don't have an agenda or minutes for this meeting."

## How a file is tied to a recording

`meeting_official_document` (dbt, `dbt_project/models/marts/meeting_official_document.sql`) has one row per recording and
file. The file and the recording must be of the same place and the same day. Then `match_basis` says why:

| `match_basis` | When | Called this meeting's? |
|---|---|---|
| `same_board` | Both names say the same board, in the same sitting, or the source itself ties the file to the recording (the same Granicus clip) | Yes |
| `only_meeting_that_day` | The recording names its board and the file doesn't, and the place has one recorded meeting and at most one agenda and one set of minutes that day | Yes |
| `same_place_and_day` | Anything else | No |

The rules prefer to say nothing rather than guess:

- "Zoning Board of Appeals" is not "Planning and Zoning Board", and "City Council Policy Committee" is not the council.
- A work session's agenda is not the evening meeting's.
- When a board has two files of one type that day and their names can't tell them apart, neither is called this meeting's.
- A recording whose title names no board (a city podcast, a monthly progress video) is never matched by the day alone.
- An Open Publica meeting whose date is only a guess counts on the board's name alone.
- A place that lists a meeting on two platforms shows its file once.

## How sure we are

RESULTS_TABLE

## Left out

- Files whose name says the meeting was cancelled.
- Swagit's agenda links: 6 of 7 tried on December 30, 2026 no longer open at the source.

## The API

- `GET /api/meeting-documents?video_id=<YouTube id or openpublica:<meeting id>>` answers `documents` (this meeting's) and
  `same_day` (the day's others). A recording we don't know answers 200 with empty lists.
- `GET /api/jurisdiction/{id}/meeting-documents?limit=<n>` answers only a place's newest meetings. The counts stay those of
  the whole place.
- `GET /api/document/proxy?url=…` opens a file on our page. It opens only addresses that are in `event_meeting_document`
  or `meeting_official_document`.

## Where the files come from

[Meeting platform readers](./meeting-platform-readers.md) lists the platforms. CivicPlus Agenda Center files came without a
board name until #5716, so most of them could be tied to a meeting only by the day. Links in the descriptions of archive.org
videos are read by #5717.
