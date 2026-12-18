---
title: Tuscaloosa YouTube catalog gap (Jul–Oct 2026)
sidebar_label: Tuscaloosa catalog gap
---

# Tuscaloosa YouTube catalog gap (Jul–Oct 2026)

Issues: [#562](https://github.com/getcommunityone/open-navigator/issues/562),
[#4332](https://github.com/getcommunityone/open-navigator/issues/4332).

## First loss (discovered 2026-11-19, #562)

### Cause

The City of Tuscaloosa channel (`UC74dczS0B3MhDhUHp2ZGRPA`) **did post** through July–October 2026. A live YouTube Data API listing of the uploads playlist for 2026-06-23 through 2026-11-15 returned **102** videos; **100** were missing from `bronze.bronze_event_youtube` on 2026-11-19. Month counts on YouTube included Jul 22, Aug 24, Sep 20, Oct 26.

The gap was **discovery not scanning this channel** during that window (not “the channel went quiet”). Other jurisdictions continued to receive transcripts in the same months.

### Fix path

1. Catalog backfill via Data API (no youtube.com HTML):  
   `python -m scrapers.youtube.backfill_channel_from_api --channel-id UC74dczS0B3MhDhUHp2ZGRPA ...`
2. Transcripts still need the VPN-guarded scraper path (`load_youtube_for_jurisdiction` with Surfshark up).
3. `channel_type` aliases (`municipality` / `unknown`) normalize to `municipal` at write time and via a one-shot bronze update.
4. dbt singular test `assert_government_channel_catalog_freshness_45d` flags government channels with no catalog video for 45+ days.

## Second loss (discovered 2026-12-17, #4332)

### What happened

On 2026-12-17 the same channel again had **0** catalog videos for July, August and October and **1** for September in `bronze.bronze_event_youtube`, after #562 / PR #615 had filled every month from June to November on 2026-11-19. The owner found it while asking about animal-shelter coverage in a Patch story whose events ran August–October.

Repaired the same day with `python -m scrapers.youtube.backfill_channel_from_api` (YouTube Data API, 130 rows upserted). Month counts after repair: June 23, July 22, August 24, September 20, October 26, November 18, December 15. Most still need transcripts.

### Cause (found 2026-12-18, #4463)

The rows were lost in the **bronze schema drop of 2026-11-30, about 07:05 CST**. A test fixture
(`tests/test_failure_grid_800.py`, run with `TEST_PG_DSN` set to the live warehouse) dropped and recreated the whole
`bronze` schema ([Bronze schema drop, 2026-11-30](../development/bronze-drop-incident-2026-11-30.md), #1607). On
2026-12-01 `bronze_event_youtube` was refilled by copying videos back from gold and intermediate tables
([bronze rebuild plan](../development/bronze-rebuild-plan-2026-11-30.md), "SELECT copy"). Those copies held only videos
that already had a transcript. #562's July–October rows of 2026-11-19 were catalog rows without transcripts, so they
were in no copy and never came back. `bronze_organization_website`, found empty the same day (#1376), went in the same
drop.

Evidence from the warehouse (read-only, 2026-12-18):

- No row in `bronze.bronze_event_youtube` has a `loaded_at` before 2026-12-01. That day 101,644 rows were loaded, the
  refill. For this channel, 444 of the rows loaded that day have no `published_at`, the "lossy copy" the rebuild plan
  warns about.
- The channel's rows loaded on 2026-12-01 match, month by month, the videos with a transcript in `gold.event_documents`:

  | Month (2026) | Rows refilled on 12-01 | Videos with a transcript in `gold.event_documents` |
  |---|---|---|
  | March | 24 | 24 |
  | April | 21 | 21 |
  | May | 17 | 17 |
  | June | 19 | 19 |
  | July | 0 | 0 |
  | August | 0 | 0 |
  | September | 1 | 1 |
  | October | 0 | 0 |

- `intermediate.int_event_youtube__jurisdiction_resolved`, the other copy source, was last built 2026-11-28 and holds
  none of this channel's videos.

So a channel lost every catalog row that had no transcript on 2026-11-30, not only Tuscaloosa's. Counting and
refilling the other channels is #4464.

### Checks added so the next loss fails loudly

1. **Nightly count check** (names the channel and month):  
   `python -m scrapers.youtube.check_channel_catalog_months --fail`  
   Compares each government channel's per-month `bronze_event_youtube` counts to the previous snapshot in `data/cache/youtube_catalog_month_counts.json`. A past month whose count went down exits non-zero.
2. **dbt hole test** `assert_government_channel_catalog_month_holes`: warns when a government channel has a zero-video calendar month between two months that still have videos (the 45-day freshness test only watches the newest video).
