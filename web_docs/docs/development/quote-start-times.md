---
title: Quotes start the video at the quote
sidebar_label: Quote start times
description: Which quote cards pass start_seconds to the player, how the pickers prefer a timed quote, and the measured share that starts at the quote.
---

# Quotes start the video at the quote

Owner, 8 Dec 2026: the YouTube video must start playing where the quote is. `topic_transcript_link.start_seconds`
(#2550) holds the second. Issues: [#2727](https://github.com/getcommunityone/open-navigator/issues/2727) (pickers and
cards), [#2725](https://github.com/getcommunityone/open-navigator/issues/2725) (Open Publica captions),
[#2726](https://github.com/getcommunityone/open-navigator/issues/2726) (fetching captions for quoted videos).

## What was wrong

No quote picker in `api/routes/topics.py` selected `start_seconds`, so the API returned it null for every quote on
2026-12-09 (0 of 51 national map quotes), and two home cards never read it.

## Picker rule

Quality ranking stays first (stance tier, then the stance round-robin). Among equally ranked candidates a quote with a
start time comes first, before recency. A timed quote never beats a better-ranked untimed one. The chronological meeting
list (`sort=newest`) is not reordered.

## Audit: every quote card path

| Path | Source of the second | Starts at the quote |
|---|---|---|
| National map state card (`StoryStatesMap`, via `topicStateQuotes`) | `/topics/{id}/states` `newest[].start_seconds` | yes |
| Home topic cards (`HomeTopicStoryCard`, `HomeCandidateTopicCard`) | same | yes (fixed here; they dropped it) |
| County hover card (`HomeShapeMap`) | `/topics/{id}/meetings?sort=people&limit=1` `start_seconds` | yes (fixed here; it read only a `t=` in the URL) |
| County pager (`CountyMeetingPager`) | `/topics/{t}/meetings-by-place` `start_seconds` | yes |
| Topic meeting list (`TopicMeetingList`) | `/topics/{id}/meetings` `start_seconds` | yes (link carries `t=`) |
| Said-quote card (`SaidQuoteCard`) | `/topics/{id}/meetings` said rows | yes (fixed here; `said_meeting` dropped it) |
| Story dot and county maps (`StoryDotMap`, `StoryCountyMap`) | passage `start_seconds` | yes |
| Data center story (`DataCenters`) | claim `start_seconds` | yes |

A quote starts at its second only where its transcript has timed captions; the rest play from 0:00.

## Measured

Share of quotes returned by `/api/topics/{id}/states` with a start time, 2026-12-09, before and after.

| Scope | Before | After |
|---|---|---|
| National map, data centers (one quote per state, 51) | 0% | 94% |
| National map, topic 100018 | 0% | 96% |
| National map, topic 100010 | 0% | 92% |
| AL, TX, NC, GA, CA, each of the three topics | 0% | 100% |

Before and after is the same data; the change is selecting and ordering by the column. More timed quotes follow from
#2725 and #2726.

## Timed captions for the videos the site quotes (#2726)

LocalView transcripts have text but no timings, so a quote from one plays from 0:00. The module
`python -m scrapers.youtube.fetch_quoted_captions` builds the priority list and fetches the captions.

- **Priority list:** the YouTube videos the state map pickers return (`/api/topics/{id}/states?quotes_per_state=3`)
  whose quote has no start time and whose bronze transcript has no segments. On 2026-12-09 the seven active topics
  quote 311 untimed YouTube videos; 215 already had timed captions (the #2550 backfill reached them) and 96 needed a
  fetch. All 67 curated topics: about 1,800 videos.
- **How it fetches:** the shared transcript client, the repo cookies file, direct egress behind the VPN guard, no
  proxy (Webshare off), 6 to 9 seconds between videos, about 4 videos a minute. A `RequestBlocked` or `IpBlocked`
  stops the run; a video with no usable captions is recorded in `bronze_transcript_fetch_attempts` and not asked
  again for 30 days. Never Gemini.
- **Where it lands:** `bronze.bronze_event_youtube_transcript.segments` on the video's existing row. The text is not
  replaced, so the quote and its topic links do not change; only where the video starts.
- **Then:** `events_text_search` (incremental) picks up the segments; `event_documents` re-reads rows whose segments
  just appeared (a few minutes only when the table build is not competing for IO; a run took over 45 minutes on
  2026-12-09 beside the #2550 backfill, so it was cancelled); `topic_transcript_link.start_seconds` is cut with the
  #2550 backfill SQL, reading `events_text_search`.
- **Measured (2026-12-09):** quotes with a start time among the seven active topics, three per state: 82.3% (878 of
  1,067) before, 92.5% (987 of 1,067) after. The rest were Open Publica meetings (filled by #2733, below) and videos without captions.
- **Nightly (#2742):** step 3e of the nightly crawl runs the module with `--from-api http://localhost:8001 --limit 200`,
  so videos newly quoted on the map get timings the night they appear. After the rebuild, the dbt operation
  `recut_start_seconds` fills empty `start_seconds` for links whose transcript got segments in the last 36 hours
  (`dbt run-operation recut_start_seconds --args '{dry_run: true}'` to count first). First run, 2026-12-09, 48 hours:
  647 of 676 links got a start time (150,226 to 150,873 of 762,431).
- **Backlog:** 246,302 LocalView transcripts have no segments. At about 4 a minute that is 43 days of continuous
  fetching; at 1,000 a night (about 4 hours) it is 246 nights. Only the quoted videos are fetched; the rest of the backlog is out of scope (owner, 2026-12-09, #2742).

## Open Publica quotes (#2733)

Open Publica's transcripts are timed, but only 1,830 of 63,343 `event_documents` rows carried the segments on 2026-12-23,
so 400,470 of 412,495 Open Publica links had no start time. The macro `recut_openpublica_start_seconds` reads the segments
from `stg_openpublica__transcript` and leaves the 32 GB `event_documents` table alone.

- **Rule:** the start of the first caption where one of the topic's keywords begins, a phrase split over two captions
  included. The captions are joined once per meeting and searched in one pass. A link whose keyword isn't in the captions
  keeps no start time, and its recording plays from the beginning.
- **Run it:** `dbt run-operation recut_openpublica_start_seconds --args '{dry_run: true}'` counts first. A run takes the
  newest meetings first and commits every batch (`batch`, default 100 meetings; `max_batches`, default all), so it can
  stop and go on later.
- **It stays filled:** when the nightly job cuts a link again, `topic_transcript_link` reads the same segments.
- **Measured:** on 2026-12-24 the full run took 42 minutes for 56,133 meetings. Links with a start time went from 12,025 to
  396,163 of 412,495 (96.0%). In a random sample of 200, the quote's words were heard between 30 seconds before and 60
  seconds after the start in 196.
