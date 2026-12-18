---
sidebar_position: 47
title: Discover step (Batch Job Status)
description: Which governments a Discover run searches for a YouTube channel (special districts last), the 60-day recheck cooldown, launch-set order, the 5-video load, and why a run resumes instead of restarting (#1591, #1593, #3563, #4557).
---

# Discover step

**1 · Discover** on `/admin/batch-jobs` runs
`packages/scrapers/src/scrapers/youtube/load_missing_county_channels.py --load`. By default it searches
**counties, cities, towns and townships, school districts, and then special districts**
(`--entities counties,cities,townships,school_districts,special_districts`, #1593, #3072, #4557) for YouTube channels
(handle patterns, YouTube API, and the jurisdiction website), then catalogs the matches into bronze with the matching
jurisdiction type.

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
  restart within the recheck window skips that website fetch and the guessed channel names, still searches YouTube, and
  continues with places whose sites are not checked yet (#3693, #4108).
- **In the launch cohort**, when the run has `--cohort data_centers`.

Jurisdictions come never-searched first, then oldest search first. If the VPN drops mid-run, Discover waits until
`vpn_guard` passes (polling every `VPN_WAIT_POLL_SECONDS`, default 30s) and retries the same jurisdiction (#700). A run
stopped by the Stop button picks up the jurisdictions it hadn't reached, rather than starting again at the top of the
alphabet.

### Stopping and resuming (#4108)

A run can be stopped at any point without losing work:

- **A found channel is loaded at once**, and only then is its place marked checked. Until #4108 a state's channels were
  loaded after its last place, so a stop in between lost them for 60 days. A load that fails leaves the place in the
  queue for the next run. Without `--load`, a place with a channel stays in the queue until something loads the CSV.
- **Finished checks aren't repeated.** `site_checked_at` covers the website and the 10 guessed channel names, which run
  before it. A place with no website gets no guesses, because a guess is only accepted when it matches a website.
- **While every API key is out of searches**, a place that needs only the search waits: first until the end of its
  state, then until the next run. The run goes on to places it hasn't tried.

To find channels that runs before #4108 lost, read their logs. This lists the places; `--apply` puts them back in the
queue, and changes nothing else:

```bash
python -m scrapers.youtube.reopen_lost_channels data/cache/batch_jobs/launch_discover_*.log
```

Leave out the log of a run that is still going: the channels in its current state aren't lost yet.

`--order launch-first` (#3563) searches the **launch set** (every county, and every city of 10,000+ people in
`public.jurisdictions`: 3,146 counties and 3,133 cities) in every state first, then everything else in every state.
`--launch-only` stops after the launch set; `--launch-min-population` changes the city threshold. The default,
`--order checked`, keeps the old state-by-state order.

`--entities counties` or `--entities municipalities` restricts a run to a single entity type (default: all five).
`--recheck-after-days 0` turns the cooldown off and searches every jurisdiction still missing a channel.

### Special districts come last (#4557)

Special districts are the water, fire, transit, housing, park and other special-purpose governments the Census counts:
39,313 in `public.special_districts`, 10,605 of them with a website. They aren't in `public.jurisdictions`. The owner
asked for them to be counted and searched, after the other types (2026-12-18).

- **Searched last.** A run does every state's counties, cities, towns and school districts first, then makes a final
  pass over every state for special districts. `--order launch-first` still ends with that pass, and `--launch-only`
  leaves them out (no special district is in the launch set).
- **Websites first.** Within a state, never-searched districts come first, and those with a website come first among
  them: the website check is free and finds most channels.
- **Progress.** Each district Discover tries gets a row in `bronze.bronze_jurisdictions_special_districts_scraped`
  (one row per district, keyed on the state and the Census id, `census_gov_id`), stamped like the other scraped
  tables. Discover makes the table and its rows itself. A loaded channel stamps the row by its id,
  `special_district_<census_gov_id>`.
- **On the page.** The Find channels row on `/admin/batch-jobs` shows Special districts last, and its total includes
  them. The list behind its count (`/admin/batch-jobs/discover-misses`) has a Special districts chip. A district
  counts as found once we hold a meeting video for it or know its channel, as with the other types.
- **Not on the site yet.** The dbt channel registry (`int_events_channels_registry`) takes only the four other types,
  so a district's channel and videos are held in bronze but don't reach place pages until special districts join
  `jurisdictions` (#2880).

### Places with no government are left out (#3905)

`funcstat` `S` (census designated places and other statistical areas), `I` (inactive) and `N` (nonfunctioning) are never
queued. They have no council and no meetings. On 2026-12-15 that was 9,750 of the 25,461 cities not searched yet, and
all 163 places queued as cities in Hawaii.

## A search hit is checked before it is saved (#3905)

When a place's own website gives no channel, Discover searches YouTube. Until 2026-12-15 it saved the first hit, whatever
it was: Jake Paul for Santa Claus, Georgia, and Matt Walsh for Shiloh. Now `choose_searched_channel` takes the hits in
order and keeps the first that passes:

1. A channel the place's own website links or embeds is kept.
2. Its title or handle must not name another government.
3. Its title or handle must name this place as a government ("City of Sky Valley", "CityOfStatham"), and the title, handle
   or description must name the state or give the place's website. The whole name must match, so "City of Richmond" is not
   Richmond Hill. The full pattern-match gate is enough too.
4. A school district, sheriff, library, church or newsroom with the place's name is refused: it isn't the governing body.

A two-letter state code counts only after a comma, in brackets, or in capitals in the title, so "in", "or" and "me" are
not read as Indiana, Oregon and Maine.

Refused hits are written with their reason to the `rejected_candidates` column of the state's CSV and are never loaded. A
real channel with a vague title can be refused, so that column is where to look for missed ones. It is a check on new
finds, not a list of old channels to delete: many good older channels have titles that name nothing.

Tests: `packages/scrapers/tests/test_searched_channel_gate_3905.py`.

## When a run needs a person (#710)

At the end of a Discover run, and again the moment the first operator block happens, the run writes
`data/cache/batch_jobs/ACTION_REQUIRED.md` and a copy named
`discover_action_required_<stamp>.md` in the same folder. One log line points at the stable file:
ERROR when something needs a person, WARNING when it does not.

**Action required** lists only blocks a person has to fix, each with what to do next:

- `quotaExceeded` — the YouTube Data API quota is spent. Wait until midnight Pacific, then re-run. Places whose search was skipped are not marked checked.
- `missing_api_key` — `YOUTUBE_API_KEY` is unset.
- `vpn_wait_exhausted` — the VPN wait ended before the tunnel came back.
- `uploads_403` — the uploads list came back forbidden, so those channels were not cataloged.

Homepage timeouts and channels the checks refused (the pattern and search gates, and a Jev refusal) are counted under **Other rejects**. They do not go in Action required. The files are a run log, not served data.

Tests: `packages/scrapers/tests/test_discover_action_log_710.py`.

## Why it used to run for hours (#1591)

The has-a-channel filter matched `jurisdiction_id LIKE 'county_%'`. Jurisdiction ids are now
`<slug>_<geoid>` (`coffee_01031`), so the filter excluded nothing, and every run re-searched every
county in the cohort at about two minutes each. For Data centers that was 130 counties per run where
about 30 were missing. Logs from Nov 21–30, 2026 show Coffee County, AL searched 33 times.

## When the page says a job is stalled

The header says Running, and names the job, when a process is writing the job's log, also when it was started outside
the page. It says stalled only when the numbers were counted just now and nothing has moved for an hour. Right after an
API restart the page opens on the last saved numbers; until the new count is in, it says "Checking…" and shows no "ago"
times (#4346). A run that ended without an exit status leaves the red box after 3 days.

