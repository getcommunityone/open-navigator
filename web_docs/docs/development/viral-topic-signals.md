---
title: Viral Topic Signals
sidebar_label: Viral Topic Signals
---

# Viral Topic Signals

Issue: [#1887](https://github.com/getcommunityone/open-navigator/issues/1887)

The **Viral** curated topic (`topic_id = 100902`, `query_id = 'viral'`) surfaces government meeting videos whose YouTube views spike far above their channel's normal baseline, paired with clustered comment timestamps when viewers point to the shared moment.

## Signals

1. **Daily video statistics snapshots (`bronze.bronze_youtube_video_stats_snapshot`)**
   - Collected via `python -m scrapers.youtube.viral_signals snapshot-views` using YouTube Data API `videos.list(part=statistics)` (50 videos per quota unit).
   - Stores `(video_id, snapshot_date, view_count, like_count, comment_count, captured_at)`.
   - `--bootstrap-from-bronze` seeds baseline snapshots from existing `bronze.bronze_event_youtube` counts.

2. **Privacy-safe comment timestamps (`bronze.bronze_youtube_comment_timestamp`)**
   - Collected for candidate spiking videos via `python -m scrapers.youtube.viral_signals fetch-timestamps`.
   - Extracts `H:MM:SS` / `M:SS` timestamps from `commentThreads.list` in memory and immediately discards commenter names, channel IDs, comment IDs, and comment text.
   - Persists **only** `(video_id, timestamp_seconds, timestamp_label, mention_count, snapshot_date, captured_at)`.
   - `int_youtube__comment_timestamp_cluster` groups mentions into 30-second buckets to identify the peak shared moment (`peak_timestamp_seconds`, `peak_timestamp_label`, `peak_timestamp_mentions`, `peak_timestamp_url`).

3. **Most replayed moments (`bronze.bronze_youtube_most_replayed`, #5924)**
   - Collected via `python -m scrapers.youtube.viral_signals fetch-peaks`, or for named videos with `--video-ids <id or link> ...`. It needs the VPN, waits 10 seconds between videos and stops at the first block.
   - Stores YouTube's own graph: 100 points a video, each with `intensity` from 0 to 1, and `peak_rank` for up to five peak moments. The opening is never a peak, because every view starts there.
   - YouTube shows a graph only for videos with enough views, and doesn't publish the number. Full meeting recordings often have none, while the news clip does, so a clip's peak still has to be found in the full recording by its words. `bronze.bronze_youtube_most_replayed_check` records the videos with none, so they are not asked again.

## Viral Level (Stars & Standard Deviations)

`int_youtube__channel_view_baseline` computes each channel's mean and sample standard deviation of `view_count` (requiring at least 5 videos with `view_count` and `stddev_samp > 0`). `viral_meeting_signal` keeps meetings with `view_count >= 500` and `view_z_score >= 2.0`:

| Viral Level | Stars | Standard Deviations (`view_z_score`) |
| --- | --- | --- |
| 5 | `★★★★★` | `z >= 20.0` |
| 4 | `★★★★☆` | `10.0 <= z < 20.0` |
| 3 | `★★★☆☆` | `5.0 <= z < 10.0` |
| 2 | `★★☆☆☆` | `3.0 <= z < 5.0` |
| 1 | `★☆☆☆☆` | `2.0 <= z < 3.0` |

## Serving

- `public.viral_meeting_signal` is published via `publish_public_serving`.
- `int_browse_entity_transcripts` includes `topic_id = 100902` (`Viral`) so `browse_*_transcript_count` reflects real counts per scope.
- `GET /api/topics/100902/meetings` serves `viral_meeting_signal` ordered by `viral_level DESC, view_z_score DESC`.

## Curated Viral Reels & Discovery Priority Categories (#5959)

Audited, owner-approved full-segment viral meeting moments are tracked in `dbt_project/seeds/curated_viral_reel_seed.csv` and served through `public.reel` (`kind = 'viral'`, 15–360 seconds, with `player` in `youtube`, `file`, `vimeo`). Every row must have `speaker_adult_verified = true`, `safety_approved = true`, clean listing/speech checks, and no minor or private resident full names.

`packages/scrapers/src/scrapers/youtube/viral_categories.py` defines the five owner-prioritized categories used when automatically identifying candidate viral reels:

| Slug | Category | Owner priority weight\* |
| --- | --- | --- |
| `challenging_officials` | Residents challenging elected officials | 10/10 |
| `development_projects` | Controversial development projects | 9/10 |
| `humor_unusual` | Humor and unusual public comments | 9/10 |
| `taxes_spending_salaries` | Taxes, spending and government salaries | 9/10 |
| `meeting_confrontations` | Unexpected meeting confrontations | 9/10 |

\* Internal owner assessment for automated candidate discovery only — never displayed on the public site as a measured rating or statistic (`CLAUDE.md`, "No Fabricated Data").
