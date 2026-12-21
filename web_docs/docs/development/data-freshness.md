---
sidebar_position: 7
title: Data freshness checks
description: Which tables CommunityOne Navigator checks for staleness, the limits, and how to run the checks.
---

# Data freshness checks

A table that stops updating looks the same as a fresh one until someone checks the dates. In November 2026, transcript
search had not been rebuilt since June, the verified channel list since May, and the homepage scrape had saved no video
links at all, and nothing reported any of it. These checks make staleness visible. They follow principle 5 of
[Context engineering](./context-engineering.md).

## In short

- **Raw and runtime tables** are checked with `dbt source freshness`, from the timestamp each load writes.
- **Tables the site and models read** have `dbt_utils.recency` tests tagged `freshness`.
- **A coverage test** fails when the homepage scrape finds YouTube links on fewer than 5% of city sites.
- **Yearly totals** (`#1752`): `int_trending_term__meeting` must match `recorded_meeting_year` per year
  (`assert_trending_meeting_base_matches_recorded_year`). `/api/topics/yoy` must match `topic_meeting_year`
  (`tests/test_api_topic_yoy.py`). The nightly crawl runs the dbt test before publish.
  `int_trending_term__jurisdiction_year` is rebuilt one state at a time so the join stays under the 5 GB
  `temp_file_limit`.
- The model tests are warnings, so a stale table never stops `dbt build` or blocks unrelated models. The nightly run
  reports them by name (`.claude/commands/nightly-crawl.md`, step 4).

```bash
cd dbt_project
.venv_dbt/bin/dbt source freshness            # raw and runtime tables
.venv_dbt/bin/dbt test --select tag:freshness # served tables and coverage
```

## YouTube uploads newer than bronze (#2682)

The priority-state catalog is step 3 of the nightly crawl (`.claude/commands/nightly-crawl.md`):
`packages/scrapers/scripts/youtube_run_priority_states_last_n.sh`. Someone starts that crawl. No GitHub
workflow in this repository schedules the script.

Without `CATALOG_FORCE=1`, the catalog asks YouTube for videos published after the newest
`published_at` already stored for that channel (`YouTubeEventsLoader.get_most_recent_video_date`).
`last_updated` is when the row was written, and a refresh rewrites it. Using that write time as the
cursor skipped uploads that landed after the newest stored video and before the refresh.

To list a channel whose public RSS feed is newer than bronze:

```bash
python -m scrapers.youtube.channel_freshness --states AL
```

The command reads `bronze.bronze_event_youtube`, then requests each channel's public RSS feed one at a
time, at least 2 seconds apart, identified as `open-navigator`, and only through the VPN. It prints
`state_code`, `jurisdiction_id`, `channel_id`, `bronze_published` and `rss_published`, and exits 1 when
any channel is behind. A feed that does not answer is left off the list.

<details>
<summary>What's checked, and the limits</summary>

| Table | Timestamp | Warn after | Fail after |
|---|---|---|---|
| `bronze.bronze_event_youtube` (YouTube catalog) | `last_updated` | 2 days | 7 days |
| `bronze.bronze_event_youtube_transcript` | `last_updated` | 2 days | 7 days |
| `bronze.bronze_events_analysis_ai` | `updated_at` | 7 days | 30 days |
| `bronze.bronze_epoch_data_centers` | `loaded_at` | 8 days | 31 days |
| `intermediate.int_events_channels` (verified channels, written by scripts) | `loaded_at` | 30 days | 90 days |
| `public.event_documents` (transcript search) | newest `created_at` | 7 days | — |
| `event_documents` vs bronze transcripts (#563) | bronze newest `created_at` − docs newest | warn if lag > 24h (`assert_event_documents_transcript_lag`) | — |
| `public.event_meeting`, `public.event_decision` | newest `extracted_at` | 14 days | — |
| `public.recent_transcribed_meeting` (homepage "What's New") | newest `meeting_date` | 14 days | — |
| `public.jurisdiction_state_aggregate` (stats) | `last_updated` | 7 days | — |
| `public.data_center_site` | newest `last_seen_on` | 14 days | — |
| `public.topic_upcoming` (what's coming up on a topic, #1311) | newest `built_at` | 2 days | — |
| City homepage scrape coverage (`tests/assert_homepage_scrape_found_links.sql`) | share with a YouTube link | under 5% | — |

The limits match how often each feed should change: the YouTube crawl runs nightly, analysis runs less often because
it's billed, Epoch publishes about weekly, and channels are rediscovered occasionally.

</details>

## Where the YouTube catalog finds channels (#2749)

The catalog keeps `bronze_event_youtube` fresh only for places it can find a channel for. Source code:
`scrapers.youtube.catalog_channels`, read by `load_youtube_events_to_postgres --channel-source`.

| Source | Channels |
|---|---|
| `counties-scraped`, `municipalities-scraped` (per place, the default of `youtube_run_priority_states_last_n.sh`) | The channel on the place's scraped row. When a single place has none there, the `auto` union below instead, so it finds what the run's pre-filter counted. A state-wide run of these sources has no fallback. |
| `stored` | The channels on the place's own stored videos (`bronze_event_youtube.channel_id`, also under the legacy `municipality_<geoid>` and `c-<ST>-<geoid>` ids). Left out: channels the classifier gated (`bronze_youtube_channel_classification`, `is_junk` or not a government, the served feed's rule) and channels stored under more than one place. |
| `auto` (`ROUND_ROBIN=0`) | The union of `intermediate.int_events_channels` (verified), `intermediate.int_events_channels_registry` (not flagged as junk) and the stored channels. Before #2749 it stopped at the first source that returned rows. |

Before the per-place catalog starts, it drops places with no channel from any of these sources and prints how many.
On 2026-12-09, 204 of the first 381 places were skipped because only the scraped table was read, and 189 of them had
a channel on their stored videos.

<details>
<summary>Decisions and why</summary>

- **dbt, not a separate script.** Source freshness and tests are dbt's own tools, run the same way as the rest of the
  pipeline, and they show up in dbt's docs.
- **Warnings for served tables.** In `dbt build`, a failing error-level test skips everything downstream. One stale
  table shouldn't stop fresh data elsewhere from building or publishing.
- **`last_updated` for the YouTube catalog.** The loader doesn't set `loaded_at` on new rows (it hasn't changed since
  June 7, 2026, while 8,494 rows were updated in two days), so `last_updated` is the column that reflects new data.
- **Coverage, not just dates.** The broken homepage scrape kept writing rows with fresh timestamps; only the share of
  rows with links showed it had found nothing.

</details>

<details>
<summary>First run, November 16, 2026</summary>

- Stale: `int_events_channels` (last loaded May 27), `event_documents` (no new transcript since June), `event_meeting`
  and `event_decision` (no new analysis in 14 days).
- Fresh: the YouTube catalog and transcripts, analyses table, Epoch load, stats rollup and data center sites.
- Coverage passed, after the homepage rescan found links on about 23% of city sites. Before it, the share was 0%.

</details>
