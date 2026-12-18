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

### Cause (evidence still needed on the owner warehouse)

The exact delete path is **not yet named with a warehouse log**. Same-day #1376 also found `bronze_organization_website` empty, which is consistent with a bronze restore, table swap, or truncate that wiped rows written after a backup point — but that is a hypothesis until someone matches a restore / truncate / `DELETE` timestamp to the loss. Record the command and time here when found; do not guess a cause into served docs as fact.

### Checks added so the next loss fails loudly

1. **Nightly count check** (names the channel and month):  
   `python -m scrapers.youtube.check_channel_catalog_months --fail`  
   Compares each government channel's per-month `bronze_event_youtube` counts to the previous snapshot in `data/cache/youtube_catalog_month_counts.json`. A past month whose count went down exits non-zero.
2. **dbt hole test** `assert_government_channel_catalog_month_holes`: warns when a government channel has a zero-video calendar month between two months that still have videos (the 45-day freshness test only watches the newest video).
