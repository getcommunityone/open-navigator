---
sidebar_position: 47
title: Discover step (Batch Job Status)
description: Which counties and municipalities a Discover run searches for a YouTube channel, the 60-day recheck cooldown, launch-set order, the 5-video load, and why a run resumes instead of restarting (#1591, #1593, #3563).
---

# Discover step

**1 · Discover** on `/admin/batch-jobs` runs
`packages/scrapers/src/scrapers/youtube/load_missing_county_channels.py --load`. By default it searches both
**counties and municipalities** (`--entities counties,municipalities`, #1593) for YouTube channels (handle patterns,
YouTube API, and the jurisdiction website), then catalogs the matches into bronze with the matching
`--jurisdiction-type` (`county` or `municipality`).

Each `--load` catalogs only the **5 most recent videos from the last 30 days** per channel (`--max-videos 5 --days 30`,
#3563); `--days 0` lifts the date limit. A launch status needs the latest meetings, not a channel's history, and the
uploads list stops at the first video older than the cutoff. API keys rotate and a spent key is set aside for the
day: see [YouTube quota and survey links](youtube-discover-quota-and-survey-links.md).

## Which jurisdictions a run searches

A county or municipality is searched only when all of these hold:

- **No channel yet.** Neither `intermediate.int_events_channels` (matched on `jurisdiction_id`) nor the
  jurisdiction's row in its scraped bronze table (`bronze.bronze_jurisdictions_counties_scraped` for counties,
  `bronze.bronze_jurisdictions_municipalities_scraped` for municipalities; `youtube_channel_id` /
  `youtube_channel_url`) has one. The scraped row is the same "done" the Discover progress bar counts.
- **Not searched recently.** Its `channel_checked_at` is empty or older than `--recheck-after-days`
  (default **60**, was 7 until #3563, which re-searched 5,470 channel-less places every week). That stamp means the
  website check and the YouTube search both finished (#770, #1593). A website check that finishes while the search is
  skipped (the daily search allowance is spent) is stamped `site_checked_at` instead. The place stays in the queue. A
  restart within the recheck window skips that website fetch, still searches YouTube, and continues with places whose
  sites are not checked yet (#3693).
- **In the launch cohort**, when the run has `--cohort data_centers`.

Jurisdictions come never-searched first, then oldest search first. If the VPN drops mid-run, Discover waits until
`vpn_guard` passes (polling every `VPN_WAIT_POLL_SECONDS`, default 30s) and retries the same jurisdiction (#700). A run
stopped by the Stop button picks up the jurisdictions it hadn't reached, rather than starting again at the top of the
alphabet.

`--order launch-first` (#3563) searches the **launch set** (every county, and every city of 10,000+ people in
`public.jurisdictions`: 3,146 counties and 3,133 cities) in every state first, then everything else in every state.
`--launch-only` stops after the launch set; `--launch-min-population` changes the city threshold. The default,
`--order checked`, keeps the old state-by-state order.

`--entities counties` or `--entities municipalities` restricts a run to a single entity type (default:
`counties,municipalities`). `--recheck-after-days 0` turns the cooldown off and searches every jurisdiction still
missing a channel.

## Why it used to run for hours (#1591)

The has-a-channel filter matched `jurisdiction_id LIKE 'county_%'`. Jurisdiction ids are now
`<slug>_<geoid>` (`coffee_01031`), so the filter excluded nothing, and every run re-searched every
county in the cohort at about two minutes each. For Data centers that was 130 counties per run where
about 30 were missing. Logs from Nov 21–30, 2026 show Coffee County, AL searched 33 times.
