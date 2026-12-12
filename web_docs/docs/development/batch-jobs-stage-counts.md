---
sidebar_position: 48
title: What each Batch Job Status row counts
description: Where the Discover, Videos, Transcripts, Analysis and Reports counts on /admin/batch-jobs come from, including LocalView and Open Publica transcripts and Jev readings (#3005).
---

# What each Batch Job Status row counts

`/admin/batch-jobs` reads every count live from the warehouse (`pipeline_stage_report` in
`api/batch_jobs/batch_job_db.py`). Until #3005, three rows counted only the old YouTube → Gemini stamps on
`bronze_event_youtube`. They missed most of what we hold, so the page looked weeks out of date while runs were live.

| Row | Counts | Last activity |
|---|---|---|
| **1 · Discover** | Places with a YouTube channel out of all scraped places. The rest show as "no channel yet" in grey: that's not a failure. A line shows the Open Publica places, whose meetings need no channel. They aren't added to the headline. | A channel found, or a Discover run trying a place |
| **2 · Videos** | YouTube caption fetches that succeeded out of those attempted | A catalog or caption stamp |
| **3 · Transcripts** | Every transcript held for meetings in the Filter, with a line per source: YouTube captions we fetched, LocalView, Open Publica. An Open Publica meeting that also has a YouTube transcript counts once. The total adds attempted YouTube videos that still have no transcript. | The newest transcript of any source |
| **4 · Analysis light** | Meetings with a Jev reading (screen, topic lean or proposition) or a lite Part 1 stamp, each meeting once. A line shows each kind. | The newest reading of either kind |
| **5 · Reports light** | Lite Part 2 stamps out of lite Part 1 stamps | A Part 2 stamp |
| **6, 7 · Full** | Deep Part 1 and Part 2 stamps | A full stamp |

## Sources

- **Transcripts:**
  - `bronze_event_youtube_transcript`. `transcript_source = 'localview'` is LocalView; every other source except
    the `tombstone:` / `excluded:` markers is a YouTube caption.
  - `bronze_openpublica_transcript` (`status = 'ok'`), placed through `gold.openpublica_jurisdiction_crosswalk`.
- **Readings:** `bronze_transcript_screen_jev`, `bronze_transcript_topic_lean_jev`,
  `bronze_transcript_proposition_jev`, and `bronze_event_youtube.policy_analysis_at`.
- **A video's state:** `bronze_event_youtube`, else LocalView (`bronze_events_localview.datasource_id` is the YouTube
  id). Three transcripts have neither. State-less rows count in the national (ALL) row only.

## Filters

A jurisdiction Filter, such as Data centers, matches `bronze_event_youtube.jurisdiction_id` and the Open Publica
crosswalk. A LocalView-only video carries no jurisdiction, so it's left out under such a Filter rather than inflating
it (#683). A state Filter, such as Priority states, uses the resolved state.

## Speed

Two of the new counts read whole tables: the readings take about 5 s and the transcripts about 2 s on the local
warehouse. The page polls every few seconds while a run is live, so each count is held for two minutes
(`_cached_counts`). Videos, failures and the YouTube stamps stay uncached.

## Times and zones

Every time the page shows (Last activity, last file, the pace, "stalled" and the ETA) comes from the API as UTC
ISO text ending in `+00:00` ([#3343](https://github.com/getcommunityone/open-navigator/issues/3343)). The
warehouse session zone is `America/Chicago`, and the stage stamps (`created_at`, `last_updated`,
`transcript_download_at`, the analysis stamps) are `timestamp without time zone`, so they hold Chicago wall time.
The API reads them in the session zone (`SHOW TimeZone`, `_session_tz`) and converts them in `_iso_ts`. Before
that, they went out with no zone, and an Eastern browser read every stamp as an hour old. Transcripts then showed
"stalled" with an ETA of months while files were landing every 20 seconds.

## Local warehouse, 2026-12-09 (national)

- Transcripts: 362,468 held (54,301 YouTube captions, 246,447 LocalView, 61,720 Open Publica). The row had shown
  156k.
- Analysis light: 46,202 meetings (40,795 with a Jev reading, 8,062 with a lite stamp). The row had shown 8k.
- Discover: 1,387 of 35,185 places with a channel, plus 742 Open Publica places.
