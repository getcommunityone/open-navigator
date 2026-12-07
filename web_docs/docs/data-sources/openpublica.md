---
title: Open Publica meetings
sidebar_label: Open Publica meetings
description: How Open Navigator loads, matches, serves and credits Open Publica's meeting transcripts and summaries.
---

# Open Publica meetings

[Open Publica](https://www.openpublica.com/) publishes machine transcripts, AI summaries and topic tags for U.S. city,
county and district meetings. Its [API](https://www.openpublica.com/api-docs) is free, needs no key, and is "offered
free for public-interest, research, and civic projects". We use it to add meetings for places we don't record
ourselves, and to add a second transcript and summary to the meetings we do record. Story: [#2186](https://github.com/getcommunityone/open-navigator/issues/2186). Loader and marts:
[#2190](https://github.com/getcommunityone/open-navigator/issues/2190). API and site:
[#2191](https://github.com/getcommunityone/open-navigator/issues/2191).

## Why

On 2026-12-06, 711 of Open Publica's 757 governments matched one of our jurisdictions, and we had meetings for only 64
of them. Their recordings come mostly from Granicus and CivicClerk archives, where our own coverage is thin.

## Pipeline

| Step | What | Grain |
|---|---|---|
| `python -m ingestion.openpublica.load --governments` | `bronze.bronze_openpublica_government` | one row per `government_id` |
| `python -m ingestion.openpublica.load --meetings` | `bronze.bronze_openpublica_meeting` | one row per `meeting_id` |
| `python -m ingestion.openpublica.load --transcripts` | `bronze.bronze_openpublica_transcript` + gzipped cache | one row per `meeting_id` |
| dbt `stg_openpublica__governments`, `stg_openpublica__meetings` | typed staging views | as bronze |
| dbt `openpublica_jurisdiction_crosswalk` (gold) | Open Publica government → our `jurisdiction_id` | one row per `government_id` |
| dbt `meeting_openpublica` (gold, published to `public`) | meetings attached to our jurisdictions | one row per `meeting_id` |

**Keys.** `meeting_openpublica` has primary key `meeting_id` and a foreign key `jurisdiction_id` → `jurisdictions`,
which is null when a government has no match. The crosswalk has primary key `government_id`.

**Matching.** Within the same state, the place part of Open Publica's "Place, State" name must equal our jurisdiction
name. Case, periods and spacing are ignored. If that fails, a trailing city/town/village/borough/township word is
dropped from both names and they are compared again. Ties go to the type the name implies (a name ending "County" or
"Parish" matches a county; any other name matches a city, then a town), and then to the larger population. School
districts are never matched.

**Places and meetings we already record.** Open Publica meetings are shown for every matched place, including places
we record ourselves (owner decision, 2026-12-06), because their transcript and summary add to our analysis. When the
same YouTube recording is also one of our analysed meetings, `in_our_archive` is true and `our_event_meeting_id` names
our meeting. Each page then links to the other, and our meeting page shows the Open Publica summary and transcript.

**Transcripts.** All of them are downloaded (owner decision, 2026-12-07; #2186). We run our own analysis on them,
and use Open Publica's summaries to grade and update ours. Running that analysis is paid, so it gets its own cost
estimate and needs the owner's yes. Run `python -m ingestion.openpublica.load --transcripts [--limit-transcripts N]`.
It fetches newest first and keeps only timed text with "Speaker N" labels; `speaker_names` and all metadata are dropped
before anything is written. Output goes to two places:

- `bronze.bronze_openpublica_transcript`: one row per `meeting_id`, holding the plain text, segment count, last
  timestamp and a status (`ok`, `empty`, `missing` or `skipped_host`).
- `data/cache/openpublica/transcripts/<meeting_id>.json.gz`: the timed segments, which the API serves.

A reduced transcript is about 44 KB gzipped plus about 40 KB of text in Postgres, so all ~65k come to roughly 5.5 GB.
The run checks free space on Windows C: (where the WSL disk image grows) and stops below `--min-free-gb` (default 15).
At one request per second, the full pull takes about 18 hours. A transcript not yet downloaded is fetched by the API
the first time a page asks for it. Transcripts are never loaded to Neon.

**Refresh.** Run `python -m ingestion.openpublica.load --governments` to pick up new governments. To pick up new
meetings, run `python -m ingestion.openpublica.load --meetings --refresh-older-than 7`, then
`dbt run -s stg_openpublica__governments stg_openpublica__meetings openpublica_jurisdiction_crosswalk meeting_openpublica`.

**Neon.** `meeting_openpublica` is served from the local warehouse only. In Neon materialize mode it publishes empty,
because about 200 MB of summaries won't fit the 0.5 GB budget. Changing that is the owner's decision.

## On the site (#2191)

| Surface | What it shows | Reads |
|---|---|---|
| `/meetings/openpublica/:meetingId` | Title, date, body and place; the summary, labelled "AI summary by Open Publica"; topics; links to the government recording, the archive copy and Open Publica; the transcript (loaded when asked for), with "Speaker N" labels and timestamps linked to the YouTube recording; a link to our own analysis when we have the same recording | `GET /api/openpublica/meetings/{meeting_id}` and `/transcript` |
| `/jurisdiction/:jurisdictionId/meetings` | "Meeting summaries & transcripts": the place's Open Publica meetings, newest first, with summary previews and topics; recordings we also analysed say "Also analysed here" | `GET /api/openpublica/meetings?jurisdiction_id=` |
| `/meetings/:id` (our meeting page) | "Also from Open Publica": their summary and transcript of the same recording | `GET /api/openpublica/meetings/by-video/{video_id}` |
| Meeting lists scoped to a state or city (`MeetingCardList`) | Open Publica meetings alongside ours, sorted by date, marked as Open Publica's. Recordings we also analysed are not listed twice | `GET /api/meetings?include_openpublica=true` (sort=recent, no content filter) |

**API parameters.**

- `GET /api/openpublica/meetings` takes `jurisdiction_id`, `state`, `city`, `q`, `exclude_ours`, `limit` (up to 100)
  and `offset`. It returns `{items, pagination, attribution}`.
- Every summary and transcript string passes through `redact_response`.
- A transcript is read from the gzipped cache. When it isn't cached yet, it is fetched from Open Publica's own hosts
  only, at most one request per second for the whole process.

**Compared with our analysis.** On the 78 meetings both sides have, our light analysis found 140 decisions where
Open Publica lists 315 outcomes. The comparison and what it means for paid analysis:
[Open Publica vs our light analysis](../development/openpublica-vs-our-analysis.md) (#2236).

## Rules we keep

- **Fair use.** Requests identify as `open-navigator` and run at most one per second (the CLI refuses a faster setting).
  They honour `429 Retry-After`, back off on server errors, and resume per government. For higher volume, the owner
  contacts Open Publica first, as their docs ask.
- **Attribution.** Each meeting is cited by title and date, with a link to its Open Publica page (`openpublica_url`). A
  summary is labelled "AI summary by Open Publica — may contain errors; the official record is authoritative."
- **Privacy** (AGENTS.md, "Privacy and data ethics").
  - The transcripts' `speaker_names` map is dropped when a transcript is read, and is never stored or served. Speakers
    appear as "Speaker N".
  - Summary and transcript text pass through serve-time name redaction (`api/privacy_redaction.py`, #1468). A private
    resident becomes "First L.", a home address becomes `[address]`, and at school boards private names are masked.
- **Source forward.** Every served row keeps `meeting_id`, `openpublica_url`, and the government's own `source_url`.

## Not used

Other meeting-search services are listed, with their terms, under
[Public meeting search and transcript services](./citations.md#public-meeting-search-and-transcript-services).
Alabama Record's terms forbid scraping, so we never fetch it.
