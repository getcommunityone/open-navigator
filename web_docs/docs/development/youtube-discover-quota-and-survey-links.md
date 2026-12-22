---
sidebar_position: 48
title: YouTube quota and survey links
description: How YouTube Discover and the catalog loaders rotate API keys and set a spent key aside for the day, and how the survey's YouTube links are resolved with cheap list calls instead of search (#3563).
---

# YouTube quota and survey links

VidNavigator's YouTube search now runs alongside the API search, so a spent quota no longer stops the search: see
[VidNavigator YouTube search in channel discovery](vidnavigator-youtube-search.md) (#4887).

YouTube Discover was the slowest part of the launch discovery plan (December 2026). It read one API key, the daily
quota ran out 27 minutes after the reset, and after that every API search came back empty without a warning (1,237
of them in one run). Meanwhile the website survey had already found YouTube links on 8,611 government sites that never
reached our YouTube tables. This page covers the fix (#3563, #716).

## API keys: rotate, set aside, log

`scrapers.youtube.youtube_api_keys` builds one pool from `YOUTUBE_API_KEY` and `YOUTUBE_API_KEY_1` to
`YOUTUBE_API_KEY_20` (repeats dropped). Discover's name and domain searches, the catalog loader
(`channels.list`, `playlistItems.list`, `videos.list`, the live-stream search) and the handle lookup all use it.

- When the API answers `quotaExceeded` or `dailyLimitExceeded`, that key is **set aside until the next midnight
  Pacific**, when YouTube resets the daily quota, and the call is retried on the next key.
- The set-aside is saved in `data/cache/youtube_api_key_state.json` (variable names and reset times only, never a
  key), so the loader subprocesses Discover starts skip the key too. Set `YOUTUBE_API_KEY_STATE_FILE` to move it.
- Every quota error is logged at **ERROR** with the variable name: `YouTube API QUOTA EXCEEDED on YOUTUBE_API_KEY_2
  ... 1 of 3 key(s) left.`
- When every key is out, each call that would have reached the API is logged as `YouTube API call SKIPPED` with what
  it was for. Discover does **not** stamp a place as checked when its API search was skipped and nothing else
  found a channel, so the next run after the reset tries it again instead of waiting out the 60-day recheck.

Extra keys add quota only if they sit in **separate Google Cloud projects**. Whether YouTube's API policy allows
spreading one product over several projects has not been checked; the safe route for more quota is the quota-increase
request (#2858).

## Survey links: list calls instead of search

`search.list` costs 100 units. `channels.list`, `videos.list` and `playlists.list` cost 1 unit for up to 50 ids.
The survey (`scrapers.discovery.survey_meeting_sources`) saves every YouTube link it finds on a government site in
`bronze.bronze_jurisdiction_meeting_source` (`platform = 'youtube'`).

```bash
# Count the links and the quota it would take (no API calls)
python -m scrapers.youtube.resolve_survey_youtube_links --dry-run

# Resolve them, launch set first, and catalog what passes (5 videos, last 30 days)
python -m scrapers.youtube.resolve_survey_youtube_links --order launch-first --load
```

It reads the links of jurisdictions with no channel in `intermediate.int_events_channels` and no video in
`bronze.bronze_event_youtube` (`--entities county,municipality` by default; `township` and `school_district` too
when named), and resolves:

| Link | Call |
|---|---|
| `/channel/UC…`, `live_stream?channel=UC…` | none: the id is in the link |
| `watch?v=`, `youtu.be/`, `/embed/`, `/shorts/`, `/live/` | `videos.list`, 50 per call |
| `playlist?list=` | `playlists.list`, 50 per call |
| `/@handle`, `/c/name` | `channels.list?forHandle`, 1 unit each |
| `/user/name` | `channels.list?forUsername`, 1 unit each |
| every channel found | `channels.list` (title, statistics), 50 per call |

A channel is kept for a jurisdiction only when it passes the checks Discover already uses:

1. **Found on the government's own site.** The page the link was on is the government's website host, or a `.gov`,
   `.mil` or state or local `.us` page (`townoffoo.ny.us`, not any `.us` site). Links the survey picked up elsewhere (a news article, for example) are dropped.
2. **Junk-channel gate.** Not `flagged_as_junk`, and not `is_government = false`, in
   `bronze.bronze_events_channels` (the loader applies the same gate again).
3. **Name check.** A title that names another government is rejected (`title_names_other_government`). A channel
   reached only through an embedded video or playlist must name this government (`names_government`), because a
   town's page can embed anyone's video.

The best channel per jurisdiction (direct links first, then the most links, then the most videos) goes into Discover's
candidates CSV with `discovery_method = survey_link` and `source_priority = scraped_official_website`. `--load` writes
one CSV per state and catalogs it with `load_channel_candidates_to_catalog.py`. The log ends with the counts not kept,
by reason.

## Related

- [Discover step](batch-jobs-discover.md): which places a run searches, the 60-day recheck and launch-set order.
- `data/cache/discovery_plan_20261214.md`: the audit and plan this came from (local, not in git).
