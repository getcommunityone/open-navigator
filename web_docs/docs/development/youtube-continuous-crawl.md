---
title: Continuous US YouTube meeting crawler
description: Design, measured baseline numbers, database contract, and operator guide for running scrapers.youtube.continuous across US YouTube meeting channels.
---

# Continuous US YouTube meeting crawler

`python -m scrapers.youtube.continuous` keeps every known US government meeting
channel current and works through older history in the time left between passes
(issue [#4444](https://github.com/getcommunityone/open-navigator/issues/4444)).

## Measured baseline (2026-12-17)

From the warehouse and the running caption job on 2026-12-17:

- **3,355 channels** hold **299,749** of our listed videos.
- YouTube counts **4,732,061** videos on those channels. About **4.47 million**
  are not listed yet, and most are not meetings.
- **130,297** listed videos have no captions: **34,915** from 2026, and
  **39,317** since 2024.
- Captions arrive at about **100 an hour** (the running job fetched 4,702 in
  about 52 hours, including blocks and VPN waits). New uploads run at about
  **400 to 700 a day**.
- A full new-video check costs **68 Data API units** for the channel list, plus
  **1 unit per channel**. We hold **4 keys at 10,000 units a day each** (40,000
  units/day total).

### Backlog arithmetic

At ~100 captions/hour (~2,400/day), before subtracting new daily uploads:

- **34,915** uncaptioned 2026 videos: about **14.5 days**.
- **39,317** uncaptioned videos since 2024: about **16.4 days**.
- **130,297** total uncaptioned listed videos: about **54 days**.

Because fetching every video indiscriminately would miss recent meetings for
weeks, each pass checks new uploads first, fetches their captions next, and
only then spends the remaining window on history sorted best-first (meeting
titles first, then newest year first).

## Order of work per pass

1. **New-video pass** over every known US channel via the YouTube Data API
   uploads playlist (`UU...`), stopping at videos already stored in bronze.
   Updates `last_new_check_at` and `newest_listed_at` in
   `bronze.bronze_youtube_channel_crawl`.
   "Known" is the verified registry, the channels that already have a stored video, and the cataloged channels
   neither of those lists (#5659, about 3,400 on 2026-12-30): new ones with no stored video yet, and special
   districts. A cataloged channel counts only when it is tied to one
   place and wasn't guessed from its name. The first check of a channel with nothing stored keeps the last 45 days
   (`FIRST_CHECK_DAYS`); its older videos wait for the history step.
2. **Captions for newly listed videos**, one request at a time through
   `vpn_guard`.
3. **History** until the next pass is due (`started_at + --pass-hours`):
   - First, captions for listed videos missing them, **best first** (meeting
     titles ahead of non-meeting titles, then newest year first: 2026, 2025,
     2024 and older).
   - Next, listing older uploads pages with spare API quota
     (`--history-api-budget`), updating `history_page_token`,
     `oldest_listed_at`, and `history_done`.

## Videos that aren't asked for yet

Each caption request costs one `--caption-delay`, so the pass skips videos that can't answer
([#5677](https://github.com/getcommunityone/open-navigator/issues/5677)).

### Not held or not finished (`captions_upcoming`)

- A video the Data API calls upcoming or live isn't asked for.
- A video with a length is already recorded, so it is asked for whatever its date says. Titles have typos.
- A video with no length waits until its `event_date` (else `published_at`) has passed. A date of today, in US Central
  time, waits for tomorrow. When the date is only the upload's UTC date, the upload time is used instead.
- Before asking about a video that has no length and was published in the last 60 days, the pass checks it with the
  Data API, 50 videos to a call, only as it gets to them. Unfinished ones are skipped. A finished one gets its length
  saved in `bronze.bronze_event_youtube.duration_minutes` (only when empty or 0).
- The checks use at most 200 quota units a pass, even with `--history-api-budget 0`. They come out of that budget when
  it isn't 0. With no quota, or if the call fails, the videos are asked anyway.
- If YouTube answers a caption request with "This live event will begin in" or "Premieres in", it counts as upcoming,
  not failed.

### No captions (`captions_waiting_retry`)

- Recorded in `bronze.bronze_transcript_fetch_attempts`, the same table `scrapers.youtube.backfill_transcripts` uses:
  captions turned off, none found, video unavailable or an empty caption track, and only for a video with a length. A
  stream that is still airing, or just over, looks the same.
- Also recorded, length or not: a private video, and a video whose YouTube account was closed or terminated.
- A recorded video is left out for 30 days after `last_attempt_at`, or for 3 days when its `published_at` or
  `event_date` is in the last 14 days (YouTube can take days to caption a long meeting).
- A row the older backfill job wrote for a network or HTTP failure doesn't count.

Anything else is asked again: a 403, 429 or block, a VPN, network or timeout error, "We're processing this video", and
any answer we don't recognize. None is recorded.

`history_left` counts every listed video still without captions, these included, so `projected_days_left` includes
them too. `captions_waiting_retry` is how many of them are waiting when the pass ends.

## Safety and stop rules

- **Shared lock:** Acquires an advisory `fcntl.flock` lock on
  `~/.cache/open-navigator/youtube.lock` (override with `--lock-path`). If
  another YouTube crawler holds the lock, this process exits with code `75`
  without touching YouTube. The lock file is never unlinked on exit.
- **Yielding from batch catalog runs (#5317):** `youtube_run_priority_states_last_n.sh catalog`
  now checks `python -m scrapers.youtube.lock_window` before starting and before
  each jurisdiction. By default it stops cleanly (exit `0`, releasing
  `youtube.lock`) after `MAX_HOURS=4` or during `YIELD_WINDOW=02:00-05:30` local
  time so the daily 2:15 AM `youtube-new-videos.service` pass is not starved.
  Override either variable (or set to `off`) when running manually.
- **One request at a time through `vpn_guard`:** Every YouTube call runs
  sequentially after `scrapers.youtube.vpn_guard.require_vpn`. If the VPN drops
  during a continuous run, the loop waits via `wait_until_vpn_up` (or exits
  with code `5` with `--no-wait-vpn`).
- **The home line while the VPN is down** (owner, 30 December 2026, #5807): once the tunnel has been gone for 90 seconds
  (`YOUTUBE_HOME_AFTER_SECONDS`), the guard lets YouTube use the home line, so that wait ends there. It goes back to
  the VPN as soon as the tunnel is up and passes its check. A tunnel that is up but fails its check still stops.
  A 403, 429 or block is never retried on the other line. If it happens on the home line, no job reaches YouTube
  from home for 12 hours (`YOUTUBE_HOME_PAUSE_HOURS`). `YOUTUBE_HOME_FALLBACK=0` turns the home line off.
- **403 / 429 / block stop rule:** On HTTP 403, HTTP 429, quota exhaustion with
  no spare key, `IpBlocked`, or `RequestBlocked`, the crawler backs off once
  (`--backoff-seconds`, default 300 s), logs the block, and pauses until the
  next pass. It never retries harder.
- **Sign-in cookies:** Optional `--cookies` (or `YOUTUBE_COOKIES_FILE`) is used
  only as `AGENTS.md` allows for government meeting videos. Cookie contents are
  never logged or printed.

## Data contract

Table `bronze.bronze_youtube_channel_crawl` (one row per channel):

| Column | Type | Notes |
| --- | --- | --- |
| `channel_id` | `TEXT PRIMARY KEY` | YouTube channel ID (`UC...`) |
| `last_new_check_at` | `TIMESTAMPTZ` | Last completed new-video check |
| `newest_listed_at` | `TIMESTAMPTZ` | Newest upload seen (`GREATEST` on conflict) |
| `oldest_listed_at` | `TIMESTAMPTZ` | Oldest upload seen (`LEAST` on conflict) |
| `history_page_token` | `TEXT` | Next `playlistItems.list` page token (`NULL` when done) |
| `history_done` | `BOOLEAN NOT NULL DEFAULT FALSE` | True once the uploads playlist reaches the end |
| `updated_at` | `TIMESTAMPTZ NOT NULL DEFAULT NOW()` | Last state update time |

## CLI

```bash
python -m scrapers.youtube.continuous [--once] [--pass-hours 6] [--states ..] [--dry-run] [--lock-path ...]
```

Common flags:

- `--once`: run a single pass and exit.
- `--pass-hours`: hours between new-video passes (default `6`).
- `--states`: comma-separated state codes (default: all US states).
- `--dry-run`: plan the pass and log counts without calling YouTube or writing state.
- `--lock-path`: shared lock path (default `~/.cache/open-navigator/youtube.lock`).
- `--wait-lock-seconds`: seconds to wait if another job holds the lock (default `0`).
- `--caption-delay`: seconds between caption fetches (default `25`).
- `--backoff-seconds`: backoff before pausing on a block (default `300`).
- `--history-api-budget`: spare Data API units per pass for older uploads (default `5000`).
- `--max-history-captions`: optional cap on history captions per pass.
- `--no-wait-vpn`: exit with code `5` immediately if the VPN is down.

Each pass emits a readable summary line and a structured JSON line prefixed
with `pass_summary=` containing `channels_checked`, `new_videos`,
`captions_fetched`, `new_captions_fetched`, `history_captions_fetched`,
`captions_failed`, `captions_upcoming`, `captions_waiting_retry`, `blocks`, `history_left`, `history_channels_left`, `projected_days_left`,
`api_units_used`, `paused_for_block`, `paused_reason`, and `paused_until`.

## The daily pass

`packages/scrapers/systemd/youtube-new-videos.timer` runs one pass a day at 2:15 a.m. Central, after YouTube's allowance
resets: new videos on every known channel, then their captions (meetings first), and then the remaining window up to 22
hours (`--pass-hours 22`, ending ~12:15 a.m. Central, 2 hours ahead of the next day's pass) working through the
uncaptioned YouTube backlog best-first (#5460). It lists no older video history (`--history-api-budget 0`), so backfilling
captions spends only the recording checks above (at most 200 units a pass, #5677). Without the daily new-video sweep, listings go stale and the
"Cities 100,000+" count falls, because that count covers only the last 30 days.

- **Cost:** one unit per channel, plus one for each channel with new videos: at most about 8,600 units for 4,295
  channels (2026-12-23). On that date the four configured keys were two distinct ones, so the allowance is 20,000 units
  a day, not the 40,000 in the baseline. Four full passes a day with the default history budget would pass it.
  The cataloged channels the other two sources miss (#5659) add about 3,400 units a pass.
  On 2026-12-30 YouTube raised our approved project to 60,000 units and 2,100 searches a day, for 6 months
  ([what was granted](../data-sources/youtube-api-audit.md#granted-2026-12-30)).
- **Lock:** it waits 30 minutes for the shared YouTube lock, then gives up with exit code 75 until the next day.

```bash
python -m core_lib.systemd_units install youtube-new-videos
systemctl --user list-timers youtube-new-videos.timer
journalctl --user -u youtube-new-videos.service | grep pass_summary= | tail -n 5
systemctl --user disable --now youtube-new-videos.timer   # stop it
```

## Install, start, stop, and read logs

The unit template lives at
`packages/scrapers/deploy/youtube-continuous.service` (`Type=simple`,
`Restart=on-failure`, `Nice=10`). It is not enabled automatically.

Install and start as a user service:

```bash
mkdir -p ~/.config/systemd/user
cp packages/scrapers/deploy/youtube-continuous.service ~/.config/systemd/user/youtube-continuous.service
systemctl --user daemon-reload
systemctl --user enable --now youtube-continuous.service
```

Check status and read logs:

```bash
systemctl --user status youtube-continuous.service
journalctl --user -u youtube-continuous.service -f
journalctl --user -u youtube-continuous.service | grep pass_summary= | tail -n 10
```

Stop or disable:

```bash
systemctl --user stop youtube-continuous.service
systemctl --user disable youtube-continuous.service
```

Run a safe one-off dry run before enabling:

```bash
.venv/bin/python -m scrapers.youtube.continuous --once --dry-run
```

## Remaining work under #4444

- Wire the other YouTube launchers (`youtube_run_priority_states_last_n.sh`,
  `api/routes/batch_jobs.py`) to take `~/.cache/open-navigator/youtube.lock`.
- Include the latest `pass_summary=` totals in the daily status email.
