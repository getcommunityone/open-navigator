---
sidebar_position: 48
title: Internet Archive Community Media (meetings and audio)
description: What archive.org's Community Media collection holds, what we read from it and what we leave alone, how we identify ourselves and pace requests, how items are matched to places, the numbers measured on 19 December 2026, and the sum the owner sees before any MP3 download or transcription (#4740).
---

# Internet Archive Community Media

Issue: [#4740](https://github.com/getcommunityone/open-navigator/issues/4740). Related:
[#4687](https://github.com/getcommunityone/open-navigator/issues/4687) (Discover worker) and
[#3483](https://github.com/getcommunityone/open-navigator/issues/3483) (YouTube sign-in cookies). The citation is in
[CITATIONS.md, Internet Archive](https://github.com/getcommunityone/open-navigator/blob/main/CITATIONS.md#internet-archive-archiveorg).

## What the collection is

The Internet Archive (archive.org, a 501(c)(3) nonprofit library) keeps a
[Community Media collection](https://archive.org/details/community_media) (`collection:community_media`). Local public,
educational and government access TV stations upload to it, and many governments' YouTube channels are mirrored into
it. On 19 December 2026 it held 3,406,416 items (archive.org search API, count query).

Each item has an `identifier`, a `title`, a `date`, a `creator` (usually the station or the government, for example
"City of Shreveport"), subject tags (state, city, channel type) and its files: the video, an MP3 of the soundtrack and
a still every minute. Items carry no transcript file. None of the 20 items we read in full had a `licenseurl`.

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

## How items match jurisdictions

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
