---
title: VidNavigator YouTube search in channel discovery
description: Why channel discovery searches YouTube through VidNavigator as well as the YouTube Data API, what it costs, and how the credit cap works.
---

# VidNavigator YouTube search in channel discovery

Issue: [#4887](https://github.com/getcommunityone/open-navigator/issues/4887). Related:
[YouTube Discover quota and survey links](youtube-discover-quota-and-survey-links.md) (#3563),
[Sponsors and supporters](sponsors.md).

## Decision

Channel discovery searches for a place's YouTube channel through two services at the same time:

- the **YouTube Data API** `search.list`, as before. Each search costs 100 of a key's 10,000 daily units, so a key
  gets about 100 searches a day, and discovery used to wait a day once the keys ran out (#3689, #4108);
- **VidNavigator** (our Gold sponsor), `POST https://api.vidnavigator.com/v1/youtube/search` in listing mode
  (`analyze: false`). This returns YouTube's own list of videos for words naming the body that meets, and discovery groups
  the videos by channel (#4922):
  - county: "Tuscaloosa County AL commission meeting";
  - school district (School, Schools, ISD, CISD or USD in the name): "Valdez City School District AK school board meeting";
  - township (Township anywhere in the name) or special district (District, Authority, Commission or Board after the
    first word, so the city of District Heights stays a council): "Hanover Township PA board meeting";
  - any other place: "Tuscaloosa AL council meeting".

  The first version said "council meeting" for every place that isn't a county. Its first 97 searches on 2026-12-20,
  mostly school districts, returned city councils and TV news, and no channel was kept.

  The same check found the loader's gate rejecting a school district's own channel: it read "school" in "Maricopa
  Unified School District" as a sign of another body. A school district's own name is now ignored in that check, as a
  special district's already was (#4557, #4922). For a school district the gate also accepts a title that names the
  district's place with "Schools", "Public Schools", "City Schools", "County Schools" or "Board of Education"
  ("Winston County Schools", "Valdez City Schools", "Winston County Board of Education"), when the state or the
  district's website ties it to the district. A single school, another district, a sheriff, a newsroom, or the city's
  own channel is still refused (#4927).

Owner, 2026-12-20: "run in parallel and use both now". VidNavigator bills these calls as "residential requests",
which suggests it reads YouTube through residential proxy addresses. Our own scraping rules (AGENTS.md, "Scraping")
forbid us from rotating proxies ourselves. The owner decided that using this vendor's search is acceptable.

## How it works

- Both searches start together for each place that still needs a search, after the website and guessed handles
  (`discover_channels` in `scrapers.youtube.youtube_channel_discovery`).
- Candidates from both go through the same checks: a hit whose title names another government is dropped, and the
  loader's acceptance gate (`_searched_channel_rejection`) decides what is kept. A channel both services find is kept
  once, with `discovery_method` `youtube_api+vidnavigator_search`.
- Statistics and the channel description come from one YouTube `channels.list` call (1 unit, not the search
  allowance) when a key can answer, so the gate can read the description for the place's website.
- When every Google key is out of searches, VidNavigator keeps searching and places no longer wait. A VidNavigator
  search that answered counts as a finished search, so the place is stamped searched whether or not a channel was
  kept (#5051). Only a failed VidNavigator call leaves it to be searched again on a later run.
- A failed VidNavigator call (HTTP error, 429, no JSON) is logged and counts as "not searched", never as "searched,
  found nothing". A 401, 402 or 403, or 5 failures in a row, stops VidNavigator search for the rest of the run.
- Each answer is cached for 60 days (the loader's recheck window) in `data/cache/vidnavigator_search_cache/`, keeping
  only the fields discovery reads. A place searched again on a later run, because its Google search was skipped, reuses
  the cached answer and costs nothing.
- A channel both services find keeps the method that found it first; `also_found_by_vidnavigator` marks it, because the
  loader ranks on `discovery_method` by exact match.
- **On by default wherever the key is set.** Any code that builds `YouTubeChannelDiscovery` while
  `VIDNAVIGATOR_API_KEY` is in the environment (a loader's `load_dotenv` puts it there) searches through VidNavigator.
  Set `VIDNAVIGATOR_SEARCH=0` to keep a run on Google only.

## Cost and cap

| Item | Value |
|---|---|
| Our account | 100 free credits a month, resetting on the 25th (sponsor, from 2026-12-14) |
| One search (20 videos) | 0.005 credits (measured 2026-12-20) |
| Search cap per billing period | 20 credits by default, about 4,000 searches (`VIDNAVIGATOR_SEARCH_MONTHLY_CREDITS`) |
| Left for speaker reads (`/extract`, 0.025 a meeting) | 80 credits, about 3,200 meetings |

**The arithmetic (2026-12-20).** 33,338 places are waiting for a channel search (2,268 counties, 14,939 cities and
16,131 townships; school and special districts not counted). Many find their channel on their own website before any
search runs, so this is the most the search could be asked for. Searching all of them through VidNavigator would cost
about 167 credits, more than a whole month's 100. At the default cap it covers about 4,000 places a month, best
first (largest population), alongside the Google keys' allowance of about 100 searches per key per day.

The spend is kept in `data/cache/vidnavigator_search_state.json` (`period_start`, `credits`, `calls`; no key), shared by
every loader process through a file lock and written whole (temp file, then rename); a failed write is logged and
never loses results already paid for. At the cap the search stops, logs one warning, and resumes on the 25th.

## Settings

| Variable | Default | Meaning |
|---|---|---|
| `VIDNAVIGATOR_API_KEY` | (in `.env`) | No key: discovery runs exactly as before |
| `VIDNAVIGATOR_SEARCH` | on | `0` turns VidNavigator search off |
| `VIDNAVIGATOR_SEARCH_MONTHLY_CREDITS` | 20 | Credits search may spend per billing period |
| `VIDNAVIGATOR_SEARCH_STATE_FILE` | `data/cache/vidnavigator_search_state.json` | Where the spend is kept |

Tests never spend credits: the root `conftest.py` sets `VIDNAVIGATOR_SEARCH=0` for every test.

## Fallback: `yt-dlp` flat search (#5197)

When **neither** the YouTube Data API (`search.list`) **nor** VidNavigator can search for a place, channel discovery
falls back to `yt-dlp` (`scrapers.youtube.ytdlp_search`) using `ytsearch15:<query>` with `extract_flat=True`. It
reuses `meeting_query()` and `channels_from_videos()` from `vidnavigator_search.py`, runs directly with **no proxy
rotation**, stops for the rest of the run after 5 consecutive failures, and marks kept candidates with
`discovery_method` = `ytdlp_search`.

| Variable | Default | Meaning |
|---|---|---|
| `YTDLP_CHANNEL_SEARCH` | on | `0` (`false`/`no`/`off`) turns the `yt-dlp` channel-search fallback off |

`conftest.py` also sets `YTDLP_CHANNEL_SEARCH=0` so unit tests never contact YouTube.
