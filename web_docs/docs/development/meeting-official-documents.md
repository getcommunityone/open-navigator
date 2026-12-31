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
- On a phone the file fills the screen. The page zooms and scrolls inside its box.
- **Other files from [town] that day**: files of the same place and date that we can't tie to this meeting. They are kept
  apart, folded, and say that we can't tell which meeting they belong to. Their buttons say "Read an agenda from that day",
  and the open file says "Not tied to this meeting".
- With no file, the page says "We don't have an agenda or minutes for this meeting." and links to the town's own list.
- A town's page shows its newest agendas and minutes, under the board's name as the town writes it. Our short code
  ("Zoning board") shows only when the town's list gives no name.

## How a file is tied to a recording

`meeting_official_document` (dbt, `dbt_project/models/marts/meeting_official_document.sql`) has one row per recording and
file. The file and the recording must be of the same place and the same day. The day is the date in the recording's title
when that is up to 10 days before the date we recorded, because a video is often put up the day after the meeting.
Otherwise it is the date we recorded: a title that gave a later day was wrong both times we checked. Then
`match_basis` says why:

| `match_basis` | When | Called this meeting's? |
|---|---|---|
| `same_board` | Both names say the same board, in the same sitting, or the source itself ties the file to the recording (the same Granicus clip) | Yes |
| `same_place_and_day` | Anything else | No |

The rules prefer to say nothing rather than guess:

- "Zoning Board of Appeals" is not "Planning and Zoning Board", and "City Council Policy Committee" is not the council.
- A work session's agenda is not the evening meeting's, and the council's own agenda is not its briefing's, even when it is
  the only file that day. A file of both ("Workshop and Regular Meeting") counts for the evening meeting.
- A file that an analyzed meeting links is this meeting's only when the names agree. Some links joined two committees of one
  day ("Public Projects" on a "Public Safety" recording).
- When a board has two files of one type that day and their names can't tell them apart, neither is called this meeting's.
- When the source itself ties two agendas of different names to one recording, only the one whose name is nearer the
  recording's is this meeting's.
- A recording filed under the council whose title is another board's ("Planning Board Meeting", "Boston School Committee",
  "Police Pension Board") doesn't take the council's files. "Miramar Commission" is Miramar's council, so it does.
- A file or a recording that names no board is never matched by the day alone, even when it is the only one that day.
- A recording of one public hearing ("Public Hearing on ...") doesn't take the council's own agenda of
  that day.
- A place that lists a meeting on two platforms shows its file once.

## How sure we are

Checked on December 30, 2026. Two reviewers, who didn't see our answer or each other's, read the file and the recording's
opening words, and said whether they are the same meeting. Files from a different meeting were mixed in, to see that they
said no when they should. The mark to call a file this meeting's is 95 in 100.

| Way to tie them | Right, of those that could be decided | Used? |
|---|---|---|
| Same board, on the day we recorded | 28 of 29 (third sample), 20 of 20 (fourth) | Yes |
| Same board, on the day in the recording's title | 26 of 29 (third sample), then 25 of 26 after the fix below (fourth) | Yes |
| The only meeting recorded that day, file names no board | 29 of 32 (first two samples) | No: under the mark |

- **The third sample changed the rule.** Two titles named a later day than the one recorded, and one named an earlier event
  ("Canvass of November 3, 2026 General Election Results"), so three files went to the wrong meeting. The title's day now
  counts only when it is the recorded day or up to 10 days before it. The fourth sample was drawn from the table built
  after that.
- **How the fourth sample was counted.** A pair is right when at least one reviewer said "same meeting" and neither found
  a different day or board on the file. Both reviewers said "same" for 18 of the 20 recorded-day pairs and 24 of the 26
  title-day pairs. We read the last two ourselves. One is a county meeting that went back into session for the item on its agenda: right. In the other, the
  automatic caption says "Monday, May 26th", a Tuesday, while the town's title and agenda both say Monday, May 18. It is
  almost certainly right, and it is counted as the one miss.
- **Files from another meeting:** both reviewers refused all 11 in the fourth sample.
- Earlier, one miss was a "post-agenda" meeting taken for the council meeting before it. The rule for sittings now tells
  them apart.

Of 72 files opened with our own viewer's code, 69 opened. A few are pictures of pages, which we show but can't search.

## Left out

- Files whose name says the meeting was cancelled.
- Swagit's agenda links: 6 of 7 tried on December 30, 2026 no longer open at the source.

## The API

- `GET /api/meeting-documents?video_id=<YouTube id or openpublica:<meeting id>>` answers `documents` (this meeting's) and
  `same_day` (the day's others). A recording we don't know answers 200 with empty lists. A recording filed under Open
  Publica's key is also found by its YouTube id.
- `GET /api/jurisdiction/{id}/meeting-documents?limit=<n>` answers only a place's newest meetings. The counts stay those of
  the whole place.
- `GET /api/document/proxy?url=…` opens a file on our page. It opens only addresses that are in `event_meeting_document`
  or `meeting_official_document`.
- **Web pages open on the government's own site (#5927).** eBoard, BoardBook and PrimeGov's portal pages are web pages, not files,
  so they have `opens_here: false` and their button opens the page in a new tab (`_WEB_PAGES` in `meeting_official_documents.py`).
- **Behind a VPN, one try over the home line (#5927).** When a site cuts the VPN's connection off, or answers 403, the proxy asks
  once more over the machine's own line, and remembers the site until the API restarts. A 403 there is final, and a 429 is
  never asked again. Production has no VPN, so it never does this.

## Where the files come from

[Meeting platform readers](./meeting-platform-readers.md) lists the platforms. CivicPlus Agenda Center files came without a
board name until #5716, so most of them are listed as other files of the day.

Files archive.org saved from governments' own websites (`source = 'web_archive'`, #5880) only fill gaps, and have stricter rules of
their own: [Agendas and minutes archive.org saved](./web-archive-government-documents.md). A PDF of theirs opens on our page and a
Word file or web page opens on archive.org.
