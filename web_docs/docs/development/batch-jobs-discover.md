---
sidebar_position: 47
title: Discover step (Batch Job Status)
description: Which governments a Discover run searches for a YouTube channel (cities of 100,000+ by default, biggest first, special districts last, recent meetings count as found), the order it tries (website first, several sites at once), the 60-day recheck cooldown, batched loads, the 5-video load, its speed, how many websites it reads at once, and why a run resumes instead of restarting (#1591, #1593, #3563, #4557, #4586, #4684).
---

# Discover step

**1 · Discover** on `/admin/batch-jobs` runs
`packages/scrapers/src/scrapers/youtube/load_missing_county_channels.py --load`. By default it searches
**counties, cities, towns and townships, school districts, and then special districts**
(`--entities counties,cities,townships,school_districts,special_districts`, #1593, #3072, #4557) for YouTube channels
(the jurisdiction website first, then guessed handles, then the YouTube API; see [How a place is searched](#how-a-place-is-searched-4586)),
then catalogs the matches into bronze with the matching jurisdiction type.

Each `--load` catalogs only the **20 most recent videos from the last 45 days** per channel (`--max-videos 20 --days 45`,
#5170; 5 in 30 days until 2026-12-23, #3563); `--days 0` lifts the date limit. A launch status needs the latest meetings, not a channel's history, and the
uploads list stops at the first video older than the cutoff. API keys rotate and a spent key is set aside for the
day: see [YouTube quota and survey links](youtube-discover-quota-and-survey-links.md).

## Cities of 100,000+ first (#5051)

On 2026-12-21 the Find channels bar had sat near 6% for a week (5,223 of 92,144 places). A place counted as searched
only when its YouTube API search finished, and four keys allow about 400 searches a day: 84,402 places at that pace is
about 210 days. (Since 2026-12-30 the limit is 2,100 a day.) The owner narrowed the launch goal:

- **The Filter "Cities 100,000+" (`cohort=large_cities`) is the default on `/admin/batch-jobs`.** It holds the
  governing cities of 100,000 people or more (Tuscaloosa, 105,797, is about the smallest): 295 cities with a council,
  319 places in all. The Discover row, its ETA and the list of places with no channel count only them. A Filter saved
  before #5051 is not reused (`batch-launch-scope-v2`), so the page opens on the new default.
- **Discover launched with that Filter searches only those cities** (`--cohort large_cities`;
  `api.batch_jobs.cohorts.large_city_jurisdiction_ids`, floor `LARGE_CITY_MIN_POPULATION`).
- **Under this Filter only recent meetings count (#5079).** A channel on file isn't enough, because it can be the wrong
  one: on 2026-12-21, 51 of the 268 cities counted as found had a channel and no proven recent meetings. The dates are
  counted within one source, so a meeting held one day and published the next is one meeting. A YouTube video already
  loaded counts by its publish date when its title names a meeting. So does a video on a city's meeting platform
  (#5110); an agenda with no video doesn't. Meetings filed under Clarke County, GA also count for Athens, because they
  are one unified government. The other Filters still count a channel.
- **Recent meetings count as found.** A place with meetings on 2 or more different dates in the last 45 days (owner, 2026-12-23,
  #5170; 30 days before, too short around the holidays: 282 of 318 cities passed at 30 and 290 at 45), from any
  source we hold (`intermediate.int_recorded_meeting`: YouTube, documents, Open Publica; and
  `intermediate.int_internet_archive_meeting`: the Internet Archive's Community Media, only items a government made or
  matched to the place's own meeting video), is found for launch. The row
  counts it done (`api.batch_jobs.held_places.recent_meetings_sql`) and Discover never searches it. On 2026-12-21 that
  rule and the channels we hold covered 226 of the 295 cities.
- **A VidNavigator search that answered is a finished search.** When every Google key is out of searches and
  VidNavigator's search answered (a cached answer counts), the place is stamped `channel_checked_at`, kept channel or
  not. A failed VidNavigator call still leaves it unstamped, so it is searched again
  ([VidNavigator YouTube search](vidnavigator-youtube-search.md)). A place stamped this way gets its next Google
  search after the 60-day recheck window, like any searched place.
- **A run that dies is restarted without the page open.** Auto-resume used to run only when someone had the page open
  (the page's `GET /api/batch-jobs/launch`): nothing ran from 12-20 20:42 to 12-21 13:15. The job-watch timer now makes
  that call every 15 minutes ([Job alerts](job-alerts.md)). The resume cap (`BATCH_JOBS_AUTO_RESUME_MAX`, default 5)
  still applies.

Smaller cities, townships, school districts and special districts stay in the Priority and All states Filters, as
before. Reading websites in Azure as well (#4687) waits until the goal widens past these cities: their websites take
minutes to read from this machine.

**The bar counts places searched (#5216).** The Discover row's headline and bar count the places searched: those with a video
or channel, those searched with nothing found, and those with a channel but no recent meetings. The line under the bar still
names each count. Until 2026-12-23 the bar counted only places with a video or channel, so the 318 cities of 100,000+ read
"290 / 318" all night after every one of them was searched. When every place in the Filter is searched and the run is still going (it may
be on other places, or rechecking these), the row says "Every place in this filter is searched." The per-type counts under the
bar, and in the per-state table, still count places with a video or channel, and say so. The header's
"last activity" also follows the running Discover's log, as the row does (#4593). The per-state table uses the same count. The headline says "places searched" and gives both numbers in full.

## Biggest places first, websites before searches (#5149)

On 2026-12-23 an all-places run spent the day's YouTube searches (about 200) on small places, state by state, while
Yonkers, Allentown and Richardson waited. About 82,000 places were not searched: over a year at that pace. A run started
from the page now uses `--order largest-first`:

- **By size, in every state.** 100,000+ people first, then 50,000+, 25,000+ and 10,000+. Each size band covers every
  state before the next one starts.
- **Websites first.** Within a band, every website is read in every state before any YouTube search is spent on it.
  Known meeting-platform links found on those pages (Granicus, Legistar, CivicClerk, Swagit, PowerDMS, etc.) are saved in
  `bronze.bronze_meeting_page_found` (`kind = 'platform'`) with no extra fetch. Under `--order largest-first --load`,
  readable platforms are read (one request at a time per host, last 45 days) before the band's YouTube search phase
  begins (#5154). Any place whose platform gives held meetings on 2 or more dates in the last 30 days is skipped by the
  search phase and marked checked for `--recheck-after-days`.
  A place still without a channel keeps its website check and waits for the band's search phase.
- **Places under 10,000 people get no YouTube search under a floor** (`--min-population 10000`, `DISCOVER_MIN_POPULATION` in
  `api/routes/batch_jobs.py`), and neither do school or special districts, which have no population. Once all 10,000+
  bands finish, `--tail-sites-only` (enabled by default for `--order largest-first --min-population > 0` without a
  cohort; `--no-tail-sites-only` disables it, #5455) continues with free **website-only** passes over places under the
  floor, school districts, and special districts (zero YouTube API search quota spent), stopping 10 minutes before
  midnight Pacific so `discover-watch` starts the next day's 10,000+ quota burst fresh at 2:05 AM CT. The "large cities"
  and "data centers" Filters set their own places, so they have no floor or tail pass. Run the command with no floor to
  search everything.

**One search per place, one set of keys per run** (#5664). A place with its own website is searched by its host. A place
whose website is on a shared host (`facebook.com`, `sites.google.com`, `swcd.mo.gov`; the list is `SHARED_HOSTS`) is
searched by its name. The run remembers when a key is out of searches for the day and doesn't ask YouTube again with it.

**The ETA** uses the places checked in the last 24 hours under any Filter. It used to count only the Filter's own, so it
grew as the list emptied: 4 cities left read as 16 hours. It counts on no more than the 2,100 YouTube searches a day our
approved project allows until 2027-06-30 ([what was granted](../data-sources/youtube-api-audit.md#granted-2026-12-30)),
because VidNavigator's monthly credits can add thousands in one day and then run out. With fewer than 20 checked in a day there is no ETA, and with
today's searches used up it is never sooner than midnight Pacific.

**"With a channel but no recent meetings"** is its own count. Discover skips a place with a channel on file, so Austin,
Huntsville, Provo and Vancouver were shown as not checked and never would have been. They need the right channel or
another source.

**The place lookup** joins the websites once. `int_jurisdiction_websites` has no index, so looking up each place scanned
100,600 rows every time.

## Which jurisdictions a run searches

A county or municipality is searched only when all of these hold:

- **No channel yet.** Neither `intermediate.int_events_channels` (matched on `jurisdiction_id`) nor the
  jurisdiction's row in its scraped bronze table (`bronze.bronze_jurisdictions_counties_scraped` for counties,
  `bronze.bronze_jurisdictions_municipalities_scraped` for municipalities; `youtube_channel_id` /
  `youtube_channel_url`) has one. The scraped row is the same "done" the Discover progress bar counts.
- **No channel in the catalog.** `bronze.bronze_events_channels` has none tied only to this place (`places_with_known_channel`,
  #5680). Junk channels and names that were only guessed don't count. On 2026-12-30, 636 queued places had one, mostly
  school districts: close to a third of a day of searches. A `--cohort` run doesn't use this rule, since it looks for
  recent meetings and a channel on file can be the wrong one.
- **Not searched recently.** Its `channel_checked_at` is empty or older than `--recheck-after-days`
  (default **60**, was 7 until #3563, which re-searched 5,470 channel-less places every week). That stamp means the
  website check and the YouTube search both finished (#770, #1593). A website check that finishes while the search is
  skipped (the daily search allowance is spent) is stamped `site_checked_at` instead. The place stays in the queue. A
  restart within the recheck window skips that website fetch and the guessed channel names, still searches YouTube, and
  continues with places whose sites are not checked yet (#3693, #4108).
- **In the launch cohort**, when the run has `--cohort data_centers`.

Within each state, jurisdictions come **best first** (#4586, #4686): never-searched before rechecks; then
**counties, cities, school districts, towns/townships, and special districts**; then the most people first
(`public.jurisdictions.population`). States still run one after another, so the biggest city of the second state waits for every place in the first,
small townships included. The command does this by default (`--order checked`); the dashboard uses
`--order largest-first` (above). `--order launch-first` (below) takes every state's counties and cities at or
above `--launch-min-population` first, but not its school districts. A place
with no population (most townships) comes after those with one. Special districts, which have no population, come
website first, then by full-time staff (`public.special_districts.full_time_employees`). Before #4586 the queue was in
name order. If the VPN drops mid-run, Discover waits until
`vpn_guard` passes (polling every `VPN_WAIT_POLL_SECONDS`, default 30s) and retries the same jurisdiction (#700). After 90 seconds with
no VPN the guard passes on the home line ([how](./youtube-continuous-crawl.md), #5807). A run
stopped by the Stop button picks up the jurisdictions it hadn't reached, rather than starting again at the top of the
alphabet.

### Stopping and resuming (#4108)

A run can be stopped at any point without losing work:

- **A found channel is loaded in a batch**, and only then is its place marked checked (#4586). A batch loads when it
  holds `--load-batch-size` channels (default 10), when its first channel has waited `--load-batch-seconds` (default
  300, so the dashboard clock keeps moving), at the end of each state, and when the run stops: the Stop button
  sends SIGTERM, which ends the run like Ctrl-C, so the waiting batch is loaded and stamped first. Until #4108 a state's
  channels were loaded after its last place, so a stop in between lost them for 60 days. A load that fails leaves the
  place in the queue for the next run; the loader reports which places it loaded, so one failure doesn't hold back the
  others. Without `--load`, a place with a channel stays in the queue until something loads the CSV. A run killed
  outright (SIGKILL, or a second Stop while the batch loads) loses only its waiting batch, whose places are
  searched again next time.
- **Finished checks aren't repeated.** `site_checked_at` covers the website and the guessed channel names. A place
  with no website gets no guesses, because a guess is only accepted when it matches a website. A `website_url` that
  isn't an address counts as a checked website too. A place with no progress row yet gets one when it is stamped:
  townships, school districts and special districts all do. Before #4735, 2,742 school districts had no row, so their
  stamps were dropped and every run read their websites again.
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

### Cities and towns before school districts (#4937)

The owner asked for every state's cities and towns to be searched before any school district (2026-12-20). A run
makes its first pass over every state for counties, cities and towns, then a pass over every state for school
districts, then the special districts pass below. Within a state, `best_first` ranks counties, then cities, then
towns and townships, then school districts, then special districts, and the most people first within each type.

### Special districts come last (#4557)

Special districts are the water, fire, transit, housing, park and other special-purpose governments the Census counts:
39,313 in `public.special_districts`, 10,605 of them with a website. They aren't in `public.jurisdictions`. The owner
asked for them to be counted and searched, after the other types (2026-12-18).

- **Searched last.** A run does every state's counties, cities and towns first, then a pass over every state for
  school districts, then a final pass over every state for special districts. `--order launch-first` still ends with
  those two passes, and `--launch-only` leaves them out (neither is in the launch set).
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

## How a place is searched (#4586)

1. **The government's own website, first.** Up to `--site-pool` places' websites are read at once, ahead
   of the place being searched, never more than one request at a time to one host. The read is the same as before:
   the `open-navigator` user agent, the VPN guard, the one home-line retry, and a 403 or 429 means stop for that host.
   Browser renders (Playwright) run one at a time. `YOUTUBE_PLAYWRIGHT_CONCURRENCY` allows more. The 60 s
   limit on a render starts when the page gets its browser, not while it waits in line (#5185). `--site-pool 0` reads one place at a time.

   **Meeting platform links (#5154).** While reading a government's already-fetched website HTML, `SiteRead.meeting_links`
   also records `(platform, canonical_url)` pairs for known meeting platforms (reusing `scrapers.meeting_pages.find._detect_vendor_platform`,
   ignoring look-alike same-host paths such as `/videos/` or `/portal/` and social links) with no extra page fetched.
   `scrapers.meeting_pages.find.record_meeting_links_from_site_read` writes those rows to `bronze.bronze_meeting_page_found`
   (`kind = 'platform'`, keyed by `(jurisdiction_id, url)`), and `has_recent_platform_meetings` checks whether the place
   already has meetings on 2+ distinct dates in the last 30 days so the search phase can skip it.

   **Guessed handle lookup before search (#5172).** Before spending a 100-unit YouTube search, Discover looks up up
   to 5 guessed handles through `channels.list?forHandle` (1 unit each), with or without a website. Found channels
   carry `discovery_method = 'handle_lookup'`. When a `PageProver` is active, a handle is kept only when its own
   channel page proves it belongs to the place (#5162). If every API key is out of quota, the place stays in the
   queue. Measured on 2026-12-23 across 60 places of 10,000+: 5 guesses each found the known channel for **8 of 60
   (13%)** at about 5 units a place (versus 87/789 = 11% from paid searches the same day).

   **How many at once (#4684).** `--site-pool auto` (the default) sizes the pool from the machine's free resources
   when the run starts and checks again every 50 places. A read is mostly a wait on the network, so the rule is:
   32 at once on an idle machine, scaled down by the 1-minute load measured against 1.5 times the cores (16 at half
   that load, 8 at or above it), and no more than 2 per free GB of memory, because a failed read can fall back to a
   browser. The pool stays between 8 and 32: auto never reads fewer at once than the old fixed default, since a busy
   machine is busy with other jobs and a read barely uses the processor. A change is logged (`Website reads at once: 8 -> 16 (...)`), and
   every `Timing:` line ends with the size in use and why, for example
   `pool 8: load 22.7 on 8 cores, 14.8 GB free`. A number (`--site-pool 12`) fixes the size. Reads already running
   finish when the pool shrinks; the next ones wait for room. One request at a time per host holds at every size.
2. **A `website_url` that can't be an address is skipped** without a request: one with spaces (street text such as
   "... lee st") or a host with no dot. The skip is counted (`malformed_website_url`) and logged.
3. **A channel the website links or embeds ends the place.** No guessed handles and no API search, so the daily search
   allowance goes to places still without a channel.
4. **Guessed handles**, one youtube.com request at a time with 0.3 s between them, as before. Only the templates that
   ever produced a kept channel are tried, best first: `CityOf{city}`, `{city}{state}`, `{city}{state_name}`,
   `City{city}`, and for counties also `{county}County`, `{county}County{state}`. Guessing stops at the first channel
   that passes the checks below, and that skips the API search too.
5. **The YouTube API — one search per place (#4686).** A place with a usable website host gets the domain search only
   (`_search_youtube_by_domain`); the name search (`_search_youtube_api`) runs only when there is no usable website.
   When every key is out of searches, the website and handle work is still stamped (`site_checked_at`) and the place
   isn't marked channel-checked, so the next run only searches. On the Batch jobs page, Discover shows both
   `site_checked` (free checks done) and `waiting_for_search` (`site_checked_at` set, `channel_checked_at` NULL), each
   with its own estimate rather than a single combined ETA.

### Speed

Measured from the Discover logs before #4586:

| | Run of 12-16 to 12-17 | Run of 12-18 |
|---|---|---|
| Places | 1,262 in 38.0 h | 216 in 2.41 h |
| Places per hour | about 33 | about 90 |
| Seconds per place: guessed handles | 49.2 | 14 |
| Seconds per place: website | 51 | 16.4 |
| Seconds per place: API | 0.1 | 0.5 |
| Seconds per loaded channel | 48.3 (about 40 of it starting processes) | 38.6 |

Where the time went: 8 of the 14 handle templates never produced a kept channel in 7,051 city and 2,558 county tries,
and handles found 7% of kept channels while costing 43% of the 12-16 run. The website gave 76% of kept channels
(402 of 528), but was read only after the handles. A website that ended in a DNS failure, timeout or dropped connection
took about 100 s, one place at a time (6.4 h of the 12-16 run). Each found channel started two Python processes, 36 to
42 s, for a load of 1 to 4 s.

Expected after #4586 (an estimate from those numbers, not yet measured): handles drop to about 4 of 10 templates, on
the about 79% of places the website doesn't settle (about 15 s per place on the 12-16 mix, 4 s on the 12-18 mix);
website waits drop to about one eighth with 8 reads at once plus a few seconds of youtube.com checks (about 9 s and
5 s); loads drop to about 2 s per place (one process per batch of 10). That is about **27 s per place (about 135 an
hour)** on the 12-16 mix and **about 12 s (about 300 an hour)** on the 12-18 mix: 3 to 4 times faster. At that rate the
86,431 places queued on 2026-12-18 take about 12 to 28 days of one process. Best first is within each state only:
the 7,827 counties, cities and school districts of 10,000 people or more across the country do **not** all come first
in a dashboard run, because states run one after another and each state's small places come before the next state's
big ones. Only `--order launch-first` puts every state's launch set (counties and cities at or above
`--launch-min-population`, no school districts) ahead of the rest.

Every 50 places the log has a `Timing:` line (places per hour and seconds per place for each phase: `site_wait`,
`site_read` in the pool, `site_links`, `handles`, `api`, `load`), and the run ends with the count of places tried. Check
it after the first hour; if it is far from the estimate, stop and say so.

Tests: `packages/scrapers/tests/test_discover_speedup_4586.py`.

**One website pool for a whole size band (#5176).** `--order largest-first` runs every state inside a size band, and each
state used to open and close its own website pool. The median batch was 5 places, so most slots sat empty. Now one pool
(`SharedSiteReads` in `discover_speed.py`) stays open across the band's states, and places are taken in the order their
websites arrive, so one slow site doesn't hold up the rest. That includes places with a stored channel link (unless
the site is already fresh or malformed), whose website is needed when the link is refused (#5185). When a stored link
is accepted, its queued or finished website read is dropped immediately so no read stays unused (#5194). A state is then worked in several rounds, and its found
channels wait across them (`WebsitePhase`) until the batch is full or old enough, not one loader process a round. One request at a time per host still holds. The VPN check
also asks the address service that answered last time first: a dead one had made each check take about 20 s, against
0.6 s now. It takes only an IPv4 answer, since the home address it is compared with is IPv4.

Measured on 2026-12-23, website phase of the 100,000+ band and the start of the next:

| | Places timed | Places per hour |
|---|---|---|
| Before | first 50 | 205 |
| Before | next 50 | 413 |
| After | 54 | 741 |

These are different places, so this is an indication, not a controlled comparison. The search phase is limited by the
daily YouTube searches, not by this. The largest cost left is guessed handles, one YouTube page at a time (#5172).

Tests: `packages/scrapers/tests/test_shared_site_reads_5176.py`.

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

### A right-name channel is judged from its own page (#5162)

A search result rarely shows the state, so step 3 refused most right-name channels: 1,003 places in five states on
2026-12-23, "Village of Oak Park" included. When that is the only reason (`nothing_ties_it_to_the_state_or_website`),
Discover now reads the channel's own `/about` and `/videos` pages (`scrapers.youtube.channel_page_proof`), and `/streams`
when `/videos` shows nothing in the last year, because live-streamed meetings are listed only there:

| The page | Result |
|---|---|
| names another country, or another state | refused |
| the name fits several governments in the same state (a city and a township) | refused, unless the title says which |
| shows no upload in the last year | refused |
| links the place's own website | kept |
| names the place's state, and the title is only the government's name | kept |
| names no state, but only one state has a government of that name (or the others are under 1/20 of a city of 100,000+), and the title is only the government's name | kept |
| anything else | refused, with the reason in `rejected_candidates` |

"Only the government's name" keeps out groups such as "Community Foundation of Whitley County". A kept channel has
`discovery_method = 'channel_page_proof'`.

YouTube's robots.txt allows those pages and not its search pages or video feed, so only they are read: through the
VPN, one at a time, a second apart, as `open-navigator`. A 403 or 429, or five unreadable pages in a row, ends the page
reads for the run, and places that needed one stay in the queue. A page is kept for a week in
`data/cache/youtube_channel_pages.jsonl`.

To re-check the answers already paid for, without a new search (a dry run unless `--apply` is given):

```bash
python -m scrapers.youtube.recover_refused_channels --min-population 10000
python -m scrapers.youtube.recover_refused_channels --min-population 10000 --apply
```

Measured on 2026-12-23 on 13 channels that governments' sites link and the search gate refuses, against every place of
the same name (366 pairs): 3 pairs were kept. All 3 were right by the channel's own links (Salem OH, Salem OR and
Aberdeen SD), and our records had credited them to another Salem or Aberdeen (#526).

Tests: `packages/scrapers/tests/test_channel_page_proof_5162.py`.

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

## One-hop internal link crawl and expanded vendor detection

In `ComprehensiveDiscoveryPipeline`, steps 3–6 previously fetched only the bare `homepage_url`, checked only four
vendor domains (`suiteonemedia`, `granicus`, `civicclerk`, `municode`), and swallowed fetch failures with
`except: pass`. `_crawl_site_links` adds a separate polite one-hop pass (`scrapers.discovery.site_link_extractor`):

- Identifies as `open-navigator` (`USER_AGENT`), checks `robots.txt` (honouring `Crawl-delay` on all hosts and
  `Disallow` on non-government hosts per `AGENTS.md`), waits between same-host requests (default `0.5s`), enforces
  HTML `Content-Type` and a 2 MB response cap, canonicalizes redirects while rejecting search-engine redirects, and
  stops crawling a host immediately on HTTP `403`, `429`, or bot-check/CAPTCHA responses.
- Fetches `homepage_url` once in `_crawl_site_links`, ranks same-host links with word-bounded meeting/agenda/video
  keywords, and follows up to `DISCOVERY_MAX_INTERNAL_PAGES` (default `4`) internal pages.
- Checks the full public-meeting vendor list allowed under `AGENTS.md` (with strict hostname checks, excluding bare
  marketing roots and Municode code-of-ordinances libraries; PowerDMS only on meeting/agenda/public paths), segment-
  bounded `/AgendaCenter` / `/DocumentCenter` / `/Legistar/` paths, on-site agenda/minutes `.pdf` links (capped at
  40 PDFs without dropping vendor portals), non-YouTube video platforms, and YouTube links.
- Records explicit fetch errors in `site_fetch_errors` (and internal-page YouTube links in `youtube_links_found`).
  (Persisting these new keys in `scripts/discovery/jurisdiction_discovery_pipeline.py`'s Postgres `payload` is tracked
  separately.)

Measured on 2026-12-25 across 10 municipalities that returned `0` finds in the prior 24h: `4/10` sites produced
finds (`75` agenda/minutes links and `2` YouTube links), and `2` fetch errors were surfaced (`SSL` hostname
mismatch and DNS failure).

Tests: `packages/scrapers/tests/test_site_link_extractor.py` and
`packages/scrapers/tests/test_discovery_context_per_task.py`.

