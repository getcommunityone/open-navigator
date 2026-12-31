---
sidebar_position: 48
title: Internet Archive Community Media (meetings and audio)
description: What archive.org's Community Media collection holds, how we fetch its free transcripts every night, how we identify ourselves and pace requests, how items are matched to places, and the sum the owner sees before any MP3 download or transcription (#4740, #5699).
---

# Internet Archive Community Media

Issue: [#4740](https://github.com/getcommunityone/open-navigator/issues/4740). Related:
[#4687](https://github.com/getcommunityone/open-navigator/issues/4687) (Discover worker) and
[#3483](https://github.com/getcommunityone/open-navigator/issues/3483) (YouTube sign-in cookies),
[#5699](https://github.com/getcommunityone/open-navigator/issues/5699) (the transcripts) and
[#5700](https://github.com/getcommunityone/open-navigator/issues/5700) (showing them on the site). The citation is in
[CITATIONS.md, Internet Archive](https://github.com/getcommunityone/open-navigator/blob/main/CITATIONS.md#internet-archive-archiveorg).

## What the collection is

The Internet Archive (archive.org, a 501(c)(3) nonprofit library) keeps a
[Community Media collection](https://archive.org/details/community_media) (`collection:community_media`). Local public,
educational and government access TV stations upload to it, and many governments' YouTube channels are mirrored into
it. On 19 December 2026 it held 3,406,416 items (archive.org search API, count query).

Each item has an `identifier`, a `title`, a `date`, a `creator` (usually the station or the government, for example
"City of Shreveport"), subject tags (state, city, channel type) and its files: the video, an MP3 of the soundtrack and
a still every minute. None of the 20 items we read in full had a `licenseurl`.

**Most meetings come with a transcript.** An earlier version of this page said items carry no transcript file. That was wrong.
On 30 December 2026, 106,178 of the items with a council, board, commission, committee or hearing title listed a caption
file (`SubRip` or `Web Video Text Tracks`), with the time of every line.

## The transcripts

Fetching them is free: no YouTube request and no AI model. We had 2,282 of them on 30 December 2026.

| List | Meetings | What it is |
|---|---|---|
| First | 30,067 | up to 5 of the newest for each place, places we hold nothing for first |
| Second | 55,644 | the rest of the meetings with a known town, one per place at a time, newest first |
| Third | 19,517 | school meetings, and meetings whose town we can't tell yet |

**The sum:** about 105,000 meetings at 1,250 an hour is about 84 hours, or 3.5 days, for all three lists. The first list alone is one
day. The order means a run that stops early has done the ones that matter. The compressed files take about 14 GB, and a run stops when
the disk has less than 20 GB left.

**How it runs**

- `python -m ingestion.internet_archive.captions --out data/cache/ia_captions --limit 500` fetches the next ones, best
  first. It skips a meeting whose YouTube transcript we hold, and one it already asked for.
- Most meetings take one request: 95 in 100 items name their caption file after themselves, so we ask for that file first and read the
  item's file list only when it isn't there. archive.org can answer "200" with an empty body for a file that doesn't exist; that counts
  as not there.
- `python -m ingestion.internet_archive.captions load data/cache/ia_captions` puts them in
  `bronze.bronze_internet_archive_transcript`: the whole text, and `segments`, a list of `{text, start, duration}`. A transcript we
  hold is never replaced by an empty answer.
- **Every night at 2:00 a.m. Central**, after the backup, `python -m hosting.archive_meetings_nightly` lists what was added to
  archive.org since the last run, gives each meeting its town, and fetches and loads the transcripts. A 403 or a second 429 stops
  it, and a failure sends one phone alert. Turn it off with `systemctl --user disable --now archive-meetings-nightly.timer`.
- **One download at a time.** While another run is fetching (`data/cache/ia_captions/.fetch.lock`), a second one asks archive.org for
  nothing. The nightly run then still lists the new meetings and loads what the other run has fetched.

**Spanish files.** About 5 in 100 meetings have only a `.es.vtt` file. In the ones we opened, the meeting was held in English and the file is
an automatic Spanish version. They are loaded with `language = 'es'`, and English topic words won't match them.

## What we use and what we don't

- **We use the metadata catalog.** `python -m ingestion.internet_archive.catalog --collection community_media --since
  2025-01-01` reads item metadata into `bronze.bronze_internet_archive_item` (one row per `identifier`) and downloads
  no media. dbt's `int_internet_archive_meeting` matches each item to a place.
- **Only "Government Access TV" items count as a government's own channel.** AGENTS.md treats a government's own
  channel as an official source of its meetings (as with its YouTube channel or Facebook page). An item tagged
  "Government Access TV" is that. Items tagged "Public Access TV" or "Educational Access TV" are made by a station or
  a school for the public, not by the government itself, so they are never matched to a jurisdiction by `creator`.
  They stay in bronze as the source gave them.
- **"Government Access TV" is not all meetings.** In our 20-item sample (below), 9 items were meetings (council,
  board of education, commission, committee); the other 11 were short public notices, events and performances. A
  transcription list keeps meetings only, by title.
- **The TV News Archive (`collection:tvnews`, 4,869,498 items) is link-only.** It is broadcasters' copyrighted news.
  We may link to it; we don't catalog, download or transcribe it unless the owner decides otherwise.
- **MP3s are not downloaded yet.** See "Before any MP3 download or transcription".

## Terms and how we read it

Checked on 19 December 2026, one request each, identified as
`open-navigator (civic research; https://github.com/getcommunityone/open-navigator)`:

- **robots.txt** (`https://archive.org/robots.txt`, HTTP 200): for `User-agent: *` it disallows only `/control/` and
  `/report/`. The scrape API (`/services/search/v1/scrape`) and the metadata API (`/metadata/<identifier>`) are not
  disallowed.
- **Terms of use** (`https://archive.org/about/terms.php`, which now redirects to `https://archive.org/about/terms`,
  HTTP 200): the page loads its text with JavaScript, so a plain request returns no terms text. A request for the
  Wayback Machine copy failed to connect. **The terms text is not verified by us.** A person reads it in a browser and
  records what it says here before the first MP3 download run.

How every read behaves (AGENTS.md "Scraping"):

- Identify as `open-navigator`; never as a browser or a search engine.
- One request at a time, at least 1 second apart (the catalog's `--min-interval` defaults to 2 seconds and refuses
  less than 1).
- A **403 or 429 means stop**, not retry.
- A dropped connection, a truncated body or a 5xx is a transient error: wait and try again (the catalog waits 30, 60,
  120 and 240 seconds, five tries in all), then stop with the cursor saved so the run resumes. During the full pull on
  19 December 2026, archive.org dropped the connection three times in about 30 minutes (`RemoteDisconnected`, and once
  an `IncompleteRead`); each retry succeeded.
- No login, and nothing behind one.

## How a meeting gets its town

`int_internet_archive__meeting_place` (#5699) gives one row per item that gets a government. No row means we can't tell, and
the meeting stays unplaced: a meeting under the wrong town is worse than a missing one. In this order:

| `match_method` | Why we believe it | Placed | With a transcript |
|---|---|---|---|
| `title` | The title names one government of the state: "Mariemont Village Council 7/28/25" | 48,953 | 32,513 |
| `source_channel` | The uploader has 3 or more recordings we already hold from YouTube, all of one government | 37,686 | 28,575 |
| `own_channel` | Tagged "Government Access TV", with one town among its tags | 28,736 | 20,493 |
| `station_town` | A station that films one town, and a title of ordinary words: "Planning Board 01.27.25" | 6,686 | 4,768 |

How we checked it, on 30 December 2026:

- **The channel rule** was tried on 7,908 recordings whose town we knew and had set aside: 99.2% were right.
- **The transcripts themselves:** in 2,656 transcripts, 81% say the town's name out loud. In the others we looked at every one that names
  another town of the state three times or more (31). One was filed wrong, and the rule that let it through was fixed.
- **Against our own YouTube record** the two disagree on about 1 in 13. We read the 40 largest groups of disagreement: in nearly all of
  them our own record had the wrong place, often a town of the same name in another state (Canby, Larkspur, Lakeville, River Falls).

A station that films several towns is never given to one of them by its tags. School channels, candidate events, ceremonies and state
legislatures are left out, and so are Open Publica's own uploads, which reach us from Open Publica.

## On the site (#5700)

`meeting_internet_archive` serves the placed items, one row per `identifier`. A YouTube video we already place keeps its place;
then the rules above; then the hand-made uploader list.

- **The day** is the one in the title when there is one, else the item's own. The item's date is usually the upload day: of
  109,736 placed items with a date in the title, 81% give a day 1 to 45 days earlier. A date still to come, or a whole number
  of years off (give or take a week), is not used. `meeting_date_source` says which won.
- **The words** go into `event_documents` as `ia:<identifier>`, so search, topics and the yearly counts read them like any other
  transcript. School and youth meetings, candidate events and unsafe titles are left out.
- **Counted once.** An item whose YouTube video we have the words of is left out. One that is the same meeting under another id
  is joined to it by its words (`int_meeting_copy__youtube`), and the YouTube copy is the main one unless the archive.org
  recording is more than twice as long.
- **The page** is `/meetings/video/ia:<identifier>`. It plays the item's MP4 beside the transcript, or archive.org's own player
  when it has no MP4. A copy opens the main copy's page.
- **The town's page** lists it with the town's other meetings. "More meeting recordings" holds only those whose words we
  don't have yet.
- **Every night** the archive meetings job rebuilds this table after its download, and the topic job reads the new words.

Reels and clips still use YouTube recordings only.

## The older match

Used for items the rules above don't place, and for YouTube mirrors.

`int_internet_archive_meeting` gives one row per `identifier`, with a nullable `jurisdiction_id` and a `match_method`:

1. **YouTube id first.** archive.org's YouTube mirrors end the identifier with the 11-character video id
   (`<prefix>-<title>-<ytid>`). When that id is in `public.meeting_video_jurisdiction`, the item takes that place. This
   reuses a match we already trust.
2. **Then `creator`, for "Government Access TV" items only.** The creator usually names the government: "City of San
   Jose, CA", "City of Albert Lea - ALTV", "Town of Camden", "X County". The parser drops a ` - <station>` suffix, reads
   a `, ST` state suffix, and reads "City / Town / Township / Village / Borough / County / Parish of X" or "X County".
   The item is matched only when exactly one jurisdiction has that name, type and state. Two or more candidates means
   no match.
3. **Otherwise no match.** The item stays unmatched rather than guessed.

**Subject state tags are not trusted on their own.** They can be wrong: "Access LaPorte County Media" is tagged
Michigan, but LaPorte County is in Indiana. A subject city tag alone never makes a match; the state comes from the
creator's `, ST` suffix when there is one.

## Measured on 19 December 2026

From archive.org's scrape API (identified as `open-navigator`, one request at a time):

| Measure | Count |
|---|---|
| `community_media` videos (`mediatype:movies`) dated 2025-01-01 to 2026-12-31 | 593,930 |
| ...tagged "Government Access TV" | 291,872 |
| ...of those, identifier ends in a YouTube id | 64,492 (1,384 channel prefixes) |
| ...of those, no YouTube id (archive.org only, each with an MP3) | about 227,000 |

The full pull took 60 pages of 10,000 items at about 14 seconds a page.
The local table holds fewer than that: see [the 30 December counts](#agendas-and-minutes-measured-30-december-2026).

Earlier the same day, a sample of the newest "city council" items held 261 YouTube ids: 65 (25%) were in
`public.meeting_video_jurisdiction` and 23 (9%) had a transcript with us. The sample is the newest uploads, so part of
the gap may be videos our crawl has not reached yet; the dbt model measures it on the whole catalog.

### Why `mp3_file` and `mp3_bytes` start empty

The scrape API lists an item's formats but not its file names or sizes. Those come from the per-item metadata API,
one call per item: 593,930 calls at one a second is about 6.9 days, over the 3-day limit in AGENTS.md "Big jobs". So
`mp3_file` and `mp3_bytes` stay NULL in the bulk catalog and are filled later only for the items chosen for
transcription, best first.

### What it means for Discover (#4687)

Discover looks for a YouTube channel for each place that has none. Matching the 2025–2026 "Government Access TV"
channels that carry YouTube ids to Discover's queue by `creator` (unique match only) found **127 of the 85,798 places**
in the queue (119 cities, 8 townships; no counties, school districts or special districts). So archive.org does not
shorten Discover's website reads by much. Its value is the meetings themselves and their audio.

## Agendas and minutes, measured 30 December 2026

Issue: [#5717](https://github.com/getcommunityone/open-navigator/issues/5717). Agendas and minutes can be found through
archive.org in three places: the descriptions of Community Media videos, the Wayback Machine's copies of government
websites, and documents uploaded to archive.org. Nothing was written to the database for these counts.

### Descriptions

The catalog now asks for each item's `description` and stores it in
`bronze.bronze_internet_archive_item.description`. A later read with no description keeps the held one. To give the
items we already hold their descriptions, without reading the whole collection again:

```bash
python -m ingestion.internet_archive.catalog --fill-descriptions --since 2025-01-01 --limit 0 --apply
```

Without `--apply` it writes nothing. It searches for `description:(agenda OR minutes)`, updates only rows we hold and
adds none. The command has not been run with `--apply` yet.

| Measure | Count |
|---|---|
| Items dated 2025 or later whose description mentions an agenda or minutes | 82,881 |
| ...already in our table | 71,795 |
| ...with `http` in the description | 31,634 |
| ...with at least one link that opens one meeting | 10,400 |
| ...with at least one link we can call an agenda, minutes or packet | 10,152 |
| ...of those, agenda / packet / minutes | 9,347 / 827 / 42 |
| Different addresses | 11,301 |
| Addresses that appear on more than one item | 904 |

**The pace,** timed with nothing written: the fill command read all 82,881 items in 9 pages of 10,000, in 1,407 seconds
(23 minutes), with one request timing out and succeeding on the retry. A first read of the same search took 852 seconds
(14 minutes).

The link counts are read without knowing which government posted each video, so a CivicPlus link on a `.org` or `.com`
site isn't counted: 754 links in 743 items. Passing the government's website counts one only when the website we hold
is on the link's own domain.

**Few are matched to a place so far.** Of the 10,152 items with such a link, **198** are in
`public.meeting_internet_archive`, the government meetings we have matched to a place. They cover 27 places and 162
place and date pairs. We already hold a document for 34 of those pairs, so 128 could gain one. The matches were built
from the incomplete catalog below. Nine more matched items have only a CivicPlus `.org` link (Coralville and Laramie,
where the website we hold is `.gov`).

**The search API can answer the wrong question.** On 30 December, the scrape API
(`/services/search/v1/scrape`) gave small pages (100 and 137 items) the answer to an earlier query that had the same
`fields` and `count`, even for a search word that matches nothing. Pages of 1,009 items and more answered their own
query in every try. So `--fill-descriptions` stops (exit 5) on a page where fewer than 9 in 10 descriptions mention
agenda or minutes. The ordinary catalog read and the nightly run stop the same way
([#5728](https://github.com/getcommunityone/open-navigator/issues/5728)): a page where more than 1 item in 100 is from
another collection, dated before `--since` or added before `--added-since` is not written, and the next run asks for it
again. A wrong page whose items all fit the query can't be told from a right one.

**The catalog is not complete.** The table holds 470,003 items. The log of the 20 December run ends at 470,000 items on
a dropped connection, and archive.org now lists 611,547 for the same query (10,000 read and 601,547 left). A full read
adds the missing items and gives every item its description:

```bash
python -m ingestion.internet_archive.catalog --since 2025-01-01 --limit 0 --fresh --apply
```

One page of that read took 91 seconds (10,000 items, 7,879 with a description), so 62 pages would take about 95
minutes. That is one page, not the whole run. `--fresh` matters: without it the read carries on from a saved position
130,000 items in, and the items before it get no description.

### Which links count

`ingestion.internet_archive.meeting_links` reads a description and returns only links that open one meeting's agenda,
minutes or packet:

- on the meeting platforms CivicClerk, Legistar, Granicus, IQM2, BoardDocs, PrimeGov, CivicWeb, eScribe, NovusAGENDA,
  Municode Meetings, Swagit, BoardBook and eBoard, on a government host (`.gov`, `.mil`, a state's `.us`) or on the
  government's own website. A CivicPlus `AgendaCenter/ViewFile` address on any other host is left out, because anyone
  can write one;
- never on a shortener, a file-sharing site or a social network;
- never a front page, a list, a calendar or a video player, and never a link the words call the next or an earlier
  meeting's;
- never a file whose name says it is a form, a schedule, the latest one or a year's worth, and never a file whose only
  number is a year.

The type comes from the address, else from the words beside the link: before it, or a label after it on the same line.
A folder such as `/agendas/` types a file only when the file is named by nothing but its date or number. When nothing
says, the type is empty: 252 of the links are like that. An address that appears for meetings on different dates is a standing link, and whoever matches
links to meetings has to drop it.

`legistar1.com`, which Legistar also uses for files, is not on the list of platforms yet.

### Wayback Machine

`python -m ingestion.internet_archive.government_documents` asks, for each government website, which addresses
captured from 2025 on say agenda or minutes. One request at a time, at least 2.5 seconds apart. A 403, a second 429 or
three refused connections in a row stop the run and keep what it read.

**Run it on this machine first.** With the VPN on, this machine looks up web.archive.org as an address that isn't
archive.org's, so the readers ask public DNS for it (`scrapers.net.public_dns`, #5812). A failed connection gets one try
over the home line (`scrapers.net.direct`, owner, 30 December 2026, #5804). A 403 or 429 never does. It can also run in GitHub
Actions (`ia-government-documents.yml`), where 19 of 27 places failed that day.

**Signing in doesn't help.** On 30 December 2026 the same towns were asked signed out and signed in with an archive.org
account's keys: 4 of 8 answered signed out, and 2 of those 4 signed in. The rest got 503, 504 or timeouts both ways. The readers
stay signed out.

A website recorded as a folder (`in.gov/towns/argos/`) is asked about that folder only, never the whole domain. That
can miss files elsewhere on a government's own domain; put the bare host in the list when the domain is theirs. A
shared domain with no folder (`in.gov`, `mass.gov`, `townweb.com`) is left out and logged, as is a site that takes in
another place's.

1,366 places have a 2026 recording, no agenda or minutes with us and a website on record. A sample of 40 of them, each
with a website no other place shares, is in
`packages/ingestion/tests/fixtures/internet_archive/government_documents_sample_40.csv`. A capture from 2025 on can be an
older document, so the summary counts addresses that name 2025 or later separately.

**The sample, 30 December 2026** (GitHub Actions run 52824964007):

| Measure | Places, of 40 |
|---|---|
| Answered | 39 (one timed out) |
| With a page or file whose address says agenda or minutes | 23 |
| With a PDF or Word file | 10 |
| With a file for one meeting | 9 |
| With an address that names 2025 or later | 10 |

The 10 places have 2,050 PDF or Word files, from 1 to 498 each. Two places reached the limit of 500 addresses, so they have
more. Many files are from earlier years: only some will match a recording. The first try, an hour before, got no answer from
6 of 7 places (503, 504 and timeouts) and stopped itself after 5 minutes.

**The sum for all 1,366 places:** 34 seconds a place is about 13 hours, one request at a time. A GitHub Actions job ends after
6 hours, so it needs three runs, best places first. If the sample holds, about 340 places would gain files (with 40 places, the
true share could be anywhere from about 14 to 40 in 100).

**Since then:** 459 places were asked from this machine on 30 and 31 December 2026, and 347 answered. What was found, how it
reaches a meeting page and how sure we are: [Agendas and minutes archive.org saved](./web-archive-government-documents.md) (#5880).

### Documents uploaded to archive.org

723 documents (`mediatype:texts`) have agenda or minutes in the title and a date of 2025 or later. We sorted them by
hand-written rules on the creator and title. The creator is typed by whoever uploaded the item, so it names a
government but does not show that the government uploaded it.

| Kind | Documents |
|---|---|
| One meeting of a town, city, county or school district | 451 |
| Many years of one government's minutes in one file | 3 |
| A government's, but the title doesn't say which state | 1 |
| US public bodies we don't list (transit, utility, library, state, university) | 82 |
| About a government, but not an agenda or minutes | 1 |
| Not a US government meeting document | 185 |

The 451 cover 14 places and 331 place and date pairs:

| Place | Documents | Dates | Dates we hold a document for |
|---|---|---|---|
| Arlington, Massachusetts | 313 | 203 | 0 |
| Freestone County, Texas | 70 | 69 | 0 |
| San Angelo, Texas | 23 | 15 | 13 |
| Southaven, Mississippi | 16 | 16 | 0 |
| Arnold, Missouri | 14 | 14 | 0 |
| Nine others (1 to 4 documents each) | 15 | 14 | 1 |

So 317 of the 331 pairs have no agenda or minutes with us. For 7 of them, all in Arlington, we hold a transcript of a
meeting on that date. The match is by place and date only, not by board. The three files of many years (Appomattox,
Virginia; Benton High School District 103, Illinois; Nottoway County, Virginia) are for places where we hold no
documents. Nothing was loaded.

## Before any MP3 download or transcription

**Waiting on the owner's yes.** No MP3 is downloaded and no transcription runs until the owner has seen this sum and
said yes for that run (AGENTS.md "GPU and paid compute"). Downloads stream, go one at a time, and each MP3 is deleted
after its meeting is transcribed. Meetings run best first, and 2026 meetings only for paid reads.

### Audio per meeting (measured)

We read the metadata of 20 randomly chosen "Government Access TV" items (2025–2026), one request every 2.5 seconds, on
19 December 2026:

- All 20 had exactly one MP3, at about 96 kbit/s.
- 9 of the 20 were meetings. Their audio ran from 32 minutes to 2 hours 50 minutes: mean 1.42 hours, median 1.38
  hours. 4 of the 9 had a YouTube id.
- Their MP3s averaged 61.5 MB.

Nine meetings is a small sample; treat the figures below as a first estimate and re-measure on the first real list.

### Per 1,000 meetings

| Measure | Per 1,000 meetings | How |
|---|---|---|
| Audio | about 1,420 hours | 1.42 h mean from the sample |
| Download (MP3s) | about 61.5 GB transferred | 61.5 MB mean; each is deleted after use, so the disk holds one meeting at a time |
| Slices sent to Gemini | about 20.5 GB | mono 16 kHz at 32 kbit/s (`openpublica_audio.SLICE_ARGS`), also deleted after use |
| Cost, interactive | about **$146** | see below |
| Cost, batch | about $73 | half the interactive rates |

Cost uses the repository's audio pass: model `gemini-3.1-flash-lite` (`llm.gemini.audio_extract.MODEL`) at the
`prices.yaml` rates read on 2026-12-10 (interactive: $0.50 per 1M audio input tokens, $0.25 per 1M text input, $1.50
per 1M output). An uploaded audio file is billed at 32 tokens a second (`AUDIO_TOKENS_PER_SECOND`), plus 2,500 prompt
tokens a meeting and 30,000 output tokens an audio hour (`EST_OUTPUT_TOKENS_PER_HOUR`). That is about $0.10 an audio
hour and $0.146 a meeting. `audio_extract.estimate_cost`, which prices at 29 tokens a second, gives $139 per 1,000.
**The output rate is an assumption the code sets high until measured**, not a measured figure.

### This month's budget

`python -m llm.usage.report --month`, run 19 December 2026 at 14:27 CST (list prices):

| Model | Spent this month | Monthly limit |
|---|---|---|
| gemini-3.1-flash-lite | $55.74 | $100 |
| All models | $193.14 | $200 |

So $44.26 is left on the transcription model and $6.86 in total this month. A 1,000-meeting run (about $146
interactive) **would pass both limits**; at $0.146 a meeting, about 47 meetings would use up the total. Claude Haiku ($90.48 of $45) and
Jev ($27.61 of $20) are already past their own limits this month.

### Not measured

- archive.org's terms text (see "Terms and how we read it").
- How many of the 291,872 "Government Access TV" items are meetings; the 9-of-20 sample only suggests about half.
- How many items are new to us: the dbt model reports it by state and type of government once the catalog is loaded.
- Transcription output tokens per audio hour for an archive.org MP3.
- Download speed from archive.org for MP3s, and so the days a run would take.
