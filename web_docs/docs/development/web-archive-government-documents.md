---
title: Agendas and minutes archive.org saved
description: How agendas and minutes from governments' own websites, saved by archive.org, reach a meeting page. What is read from an address, which copy a reader opens, how sure we are, and what is left out (#5880).
---

# Agendas and minutes archive.org saved

Many governments put agendas and minutes on their own website and nowhere else. The Wayback Machine keeps copies of those
sites. We asked it which addresses on 459 government websites say agenda or minutes
([how we ask](./internet-archive-community-media.md#wayback-machine)). 347 answered, and 311 of them had at least one address.
This page says what happens to those addresses (#5880).

## From an address to a meeting page

| Step | Where | Rows on 31 December 2026 |
|---|---|---|
| Every address, whole | `bronze.bronze_web_archive_government_document` | 51,330 from 311 places |
| The agendas and minutes among them, with a day | `int_web_archive_meeting_document` | 19,154 from 180 places |
| Those no other source has | `event_meeting_document`, `source = 'web_archive'` | 18,893 from 179 places |
| Those of a day we have a recording for | `meeting_official_document`, `source = 'web_archive'` | 2,954 from 102 places |

To load more folders of answers, then build the three models:

```bash
python -m ingestion.internet_archive.load_government_documents --folder <dir> [--folder <dir>] [--apply]
```

Without `--apply` it only counts. Loading a folder again adds nothing. A newer copy of the same address replaces the older
copy's address and time.

**What it adds.** 2,287 recordings gained a file, and 2,281 of them had none before. 515 gained their own agenda, packet or
minutes (600 files, 33 places), and none of the 515 had its own before. 1,814 gained files of the same place and day (2,354
files, 95 places), which the page lists apart.

**What it changes for other sources.** Nothing: built without these files, `meeting_official_document` has the same rows for
every other source.

## What is read from an address

We hold only the address, not the file. dbt reads three things from it.

- **The day.** It must name one full day, in the file's name or its own folder: `2026-01-05`, `01052026`, `5.14.25`,
  `January 5 2026`, or CivicPlus's `_01052026-2915`. An address with two
  different days, a month alone, a document number or an upload folder (`/2025/06/`) gives no day. Nor does one that can be read
  two ways (`05-12-25-2025`), and a version number beside a day isn't part of it (`Agenda_1_8-26-24` is 26 August 2024). The day
  the minutes were approved or posted isn't the meeting's. Only past days count: a saved copy can't say that a meeting to come was
  called off.
- **The kind.** Agenda or minutes, from the file's name, or from its folder when the name holds only a day and a board. A packet
  is an agenda whose name says so.
- **The board.** From the file's name, or from the nearest folder named after one board. A reader sees the name only when every
  word of it is plain: a kind of body ("council", "commission", "board"), a topic, or the place's own name. Initials are written
  out when the folder says what they stand for (`/planning-commission/pc-agenda…`). Initials nothing explains (`AHPPC`, `PC`), a
  person's name and scraps of a file name give no name, so 13,597 of the 19,154 files have none. A CivicPlus address names no board.
  A file with no name is never called a meeting's own, and it goes when another source has any file of that kind for that day.

## Which recording it belongs to

The rules are those of [Agendas and minutes on meeting pages](./meeting-official-documents.md): same place, same day, same board,
same sitting. A name read from an address is thinner than one a platform gives, so these files have extra rules. Other sources
are judged as before.

- The file's name may hold no word that the recording's name lacks ("Canoe Launch City Council" is one item's paper).
- A conference isn't a regular meeting, a county council isn't the county commissioners, and a board of health isn't the county's
  board.
- A memo on one lettered agenda item ("City Council … Agenda P") is not the meeting's agenda, and is left out.
- The recording may not name another town, or a township that shares the town's name.
- When another source has the board's file of that kind, the saved one is not shown.

## Whose file it is

- **The website must be this place's.** The lookup gave the City of Los Altos' website to the Town of Los Altos Hills, so 63 files
  were filed under the wrong town. A file is left out when another place lists that website as its own and the website's name
  holds that place's name but not this one's. The website itself is corrected in `jurisdiction_website_pair_denylist`.
- **A county board's file on a city's website isn't the city's**: the Lancaster County personnel board on Lincoln, Nebraska's, or a
  region's homelessness boards on Redding, California's. A meeting the two held together is kept.

## When a government takes a file down

archive.org keeps copies of files a government has since removed, and we would show them. So:

- **It put up a redacted copy.** No other copy is shown: none of that place, day, kind and board, and none with the redacted file's
  name. If either address doesn't say which board it is, we treat them as the same board. The redacted file is looked for among every
  address we hold, also those that aren't listed as an agenda or minutes. This was found in Graham, North Carolina, where the first
  copy of a planning board packet was shown beside the redacted one.
- **It took the file down and put up nothing.** An address can't tell us that. 9 of the 40 original addresses we opened were gone, and
  most sites lose files when they are rebuilt, so a missing file alone doesn't take ours out. We show the saved copy.
- **Someone asks us to take a file out** (the government, or a person named in it). We take it out, as
  [Privacy and data ethics](./privacy-and-data-ethics.md) says: add the original address to `asked_to_remove` in
  `int_web_archive_meeting_document.sql` and build the three models. The address stays in bronze and is never served. The copy at
  archive.org is theirs: the person or the government asks archive.org to remove it.

## Which address a reader gets

**The copy archive.org saved.** On 31 December 2026 we opened 40 of the original addresses (38 different ones), one at a time:

| What happened | Of 40 |
|---|---|
| The file or page opened | 15 |
| Gone (404) | 9 |
| The site refused our reader (bot check or 403), or had already refused it | 8 |
| No secure connection: the site sends an incomplete certificate, or never finished connecting | 8 |

A person's browser would open some of the last two groups, but our viewer asks from our own server, so it would show 15 of 40.
We also opened 18 saved copies, some of them of files the original site didn't give us. All 18 opened.

A PDF opens in our viewer. Its address has `if_` after the time, which gives the file and not archive.org's page around it. A Word
file or a web page opens on archive.org. The page names the source as "The government's own website, saved by archive.org".
`int_web_archive_meeting_document.original_url` keeps the government's own address.

Our viewer asks public DNS where archive.org is, because the lookup behind a VPN can give a wrong address (#5812).

## How sure we are

Checked on 31 December 2026, by comparing each address with the recording's title, board and day. The mark is 95 in 100.

| Sample of 40 `same_board` matches | Right | What was wrong, and the rule it gave |
|---|---|---|
| First | 38 | A neighbouring township's trustees filed under Memphis, Michigan. One Biloxi file with an unclear name is counted as wrong |
| Second | 38 | An Indiana county council's agenda on the commissioners' recording; a borough's agenda on a township's recording |
| Third | 39 | The county commissioners' minutes on a board of health recording |
| Fourth | 38 | Two Evanston, Illinois files were staff memos on one agenda item |
| **Fifth, from the table as built, after all the rules** | **40** | Nothing |

After a review, the rules for names, days, websites and redacted copies were tightened and the table was built again. A new
sample of 40 from it was right 40 times out of 40, and we read the different pairs of names in it
again, except for Biloxi and Norfolk, Nebraska, which we saw only in the sample.

So the last two samples are 40 of 40. Forty is a small sample: a few wrong matches in 100 could still be there. Most were judged by the
address alone. We opened the first page where the address left a doubt. Between samples we also read every different pair of
names in the table, not only the sampled ones; that is how "Canoe Launch" was found.

## Left out

- Pages that list files, calendars, searches, and CivicPlus's "PreviousVersions" lists, which name a version but don't open it.
- Web pages, except on three sites (Fargo, Montezuma County and Eagle Mountain). We opened 17 pages of 17 sites: on these three the page is
  the agenda or minutes itself, and on the others it is a page about the file, a calendar entry or a bot check.
- Cancelled meetings, forms, attachments, staff reports, bids and exhibits.
- **Anything about a private person:** job applications, personnel files, discipline, a student's hearing, court cases, complaints
  and arrests. **Anything explicit.** The words are matched against the whole address, and a dbt unit test holds an example of
  each. Bronze keeps those addresses. They are never served.
- Second copies: a draft when there is a final, an older saved copy, and one file put in two boards' folders.
- **Copies saved more than 14 days before the meeting.** CivicPlus lists a year of empty agendas in advance, so an early copy is a
  page with no text. Minutes saved before their own meeting are left out too.
- CivicPlus "Agenda" entries of South Fulton, Georgia (the five we could read were two ordinances, a
  resolution, a contract and a map)
  and Montgomery County, Indiana (both we opened were minutes). Their other files stay.

## What is still missing

- 112 of the 459 websites did not answer, even when asked twice.
- We hold the addresses of these files, not their text, so search and topic pages don't find words inside them.
- Initials such as "PB" or "HDC" with no folder to explain them give no name, so those files are listed as other files of that day.
- Other places may file something else under CivicPlus's "Agenda", as South Fulton does. We opened only a few places' entries.
