---
sidebar_position: 47
title: Discover step (Batch Job Status)
description: Which counties a Discover run searches for a YouTube channel, the recheck cooldown, and why a run resumes instead of restarting (#1591).
---

# Discover step

**1 · Discover** on `/admin/batch-jobs` runs
`packages/scrapers/src/scrapers/youtube/load_missing_county_channels.py --load`. It searches for each
county's YouTube channel (handle patterns, YouTube API, the county website), then catalogs the matches
into bronze.

## Which counties a run searches

A county is searched only when all of these hold:

- **No channel yet.** Neither `intermediate.int_events_channels` (matched on `jurisdiction_id`) nor the
  county's row in `bronze.bronze_jurisdictions_counties_scraped` (`youtube_channel_id` /
  `youtube_channel_url`) has one. The scraped row is the same "done" the Discover progress bar counts.
- **Not searched recently.** Its `channel_checked_at` is empty or older than `--recheck-after-days`
  (default **7**). Every county a run tries is stamped, found or not (#770).
- **In the launch cohort**, when the run has `--cohort data_centers`.

Counties come never-searched first, then oldest search first. If the VPN drops mid-run, Discover waits until
`vpn_guard` passes (polling every `VPN_WAIT_POLL_SECONDS`, default 30s) and retries the same county (#700). A run
stopped by the Stop button picks up the counties it hadn't reached, rather than starting again at the top of the
alphabet.

`--recheck-after-days 0` turns the cooldown off and searches every county still missing a channel.

## Why it used to run for hours (#1591)

The has-a-channel filter matched `jurisdiction_id LIKE 'county_%'`. Jurisdiction ids are now
`<slug>_<geoid>` (`coffee_01031`), so the filter excluded nothing, and every run re-searched every
county in the cohort at about two minutes each. For Data centers that was 130 counties per run where
about 30 were missing. Logs from Nov 21–30, 2026 show Coffee County, AL searched 33 times.

## Not covered yet

Discover searches **counties only**. Municipalities missing a channel are counted on the progress bar
but no Discover run searches them.
