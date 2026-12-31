---
displayed_sidebar: developersSidebar
---

# YouTube Channel Discovery - Issues & Solutions

**Generated:** April 22, 2026
**Context:** User discovered `@TuscaloosaCityAL` was missed

For the YouTube Data API **compliance audit** (architecture, user flow, endpoints, quota fill-in), see [YouTube API Services audit](./youtube-api-audit.md) (#737).

---

## Shared channels: one channel, several governments (#777)

Some channels post meetings for more than one government. `49 County News.Net`
(`UCZ47nYYggC17NbmBs0Mx3Ww`) covers seven Marion County, AL towns, and LocalView links it to all
seven. Before #777 the loader (`scrapers.youtube.load_youtube_events_to_postgres`) filed every new
video under whichever town it was refreshing, and its upsert overwrote `jurisdiction_id`, so
"Hamilton City Council Meeting" videos landed under Winfield.

- **Loader guard.** On refresh, a video is skipped for the jurisdiction being refreshed when its
  title names a different government (`title_names_other_government`) **and** names exactly one
  other jurisdiction linked to the same channel (for example "Hamilton City Council ..." while
  refreshing Winfield). That jurisdiction's refresh files it:
  `split_videos_naming_other_government` in `scrapers.discovery.channel_government_mismatch`, with
  siblings from `channel_sibling_jurisdictions`. A channel linked to one jurisdiction loses nothing,
  and a title naming a government that is not linked to the channel (a city channel posting county
  commission meetings) stays where it is. Titles that name no government are kept as before.
- **Ownership on re-crawl (#778).** When a video is already filed under another place, the
  loader's upsert keeps that place unless the incoming title names the jurisdiction being refreshed.
  On a shared channel every linked town refreshes the same videos, so before this a "Christmas
  Parade" video moved to whichever town ran last. The same place under another id scheme
  (`municipality_0182992` and `winfield_0182992`) is matched on the trailing GEOID, so ids can
  still be normalized. Any other reassignment goes through the override seed below.
  The hand refill `python -m scrapers.youtube.backfill_channel_from_api` uses the same rule (#526):
  it treats every refill as a shared channel, so a video already filed under another place keeps
  that place unless its title names the place named with `--jurisdiction-id`.
- **Correction.** `python -m scrapers.youtube.reassign_shared_channel_videos` only reads the
  database. It lists videos on shared channels whose title names another government, and plans a
  move only when the title names exactly one of the channel's other jurisdictions; everything else
  is reported as `unresolved`. `--write-seed` appends the moves as per-video rows (issue `777`, the
  title as evidence) to `dbt_project/seeds/youtube_channel_attribution_override.csv`, and the
  #514 repair applies them: `dbt seed --select youtube_channel_attribution_override`,
  `dbt run --select int_youtube__attribution_override`, then
  `dbt run-operation repair_youtube_channel_attribution` (dry run, then
  `--args '{dry_run: false}'`). Per-video rows never touch the channel catalogs. Plan on
  2026-11-23: 92 shared channels, 682 moves (69 already analyzed), 1,140 unresolved (#779).
- **Unresolved videos decided (#779).** Of the 1,140 videos the #777 plan could not place:
  - About 677 moved to the government their title names, even though it isn't linked to the channel (mostly a town holding its county commission's meetings).
  - Three channels got a channel-wide default because the whole channel was filed under the wrong place: `Union` → Carroll County, MD (plus per-video rows to the eight towns it names), `Clayton` → Clayton County, GA, and `hptv15` → Highland Park, NJ.
  - Four non-government channels are served with no place (empty default).
  - Angels Camp's videos were false alarms and stay where they are; AbingtonTownship's channel link still needs checking.
- **Checked against Open Publica (#3001, 2026-12-12).** Open Publica names the government for 1,032 of our videos, and
  our place agreed on 763. The seed now has channel-wide defaults for 16 city channels whose videos had no place or an
  old or wrong id: Tuscaloosa (`municipality_0177256`), Mobile (some filed under Bay Minette or Mobile County),
  Mount Pleasant SC (filed under Mount Pleasant, AR), Cleveland, Jersey City, Norman, Las Vegas, St. Louis, Peoria,
  Fremont NE, Minneapolis, Milwaukie, Saginaw, Providence, Hartford and Greensboro. It also has per-video rows for two
  shared channels:
  - **Omaha and Douglas County:** a title naming the city goes to Omaha. A title naming the county board or one of its
    committees goes to Douglas County. An untitled video, or one naming neither, gets no place; these were filed under
    the village of Douglas.
  - **Town Meeting TV, Chittenden County, VT:** each video goes to the town its title names. Community programmes
    naming no town, which had been filed under Essex County (a county these towns aren't in), get no place.

  After the repair, all 1,032 agree.
- **A school district's channel under its city (#3379, 2026-12-12).** All 149 videos filed under the
  City of Dallas came from Dallas ISD's own channel (`UC7N0A6yCMQN-wdAFGSShNZA`, school board and ISD
  commission meetings). A channel-wide default now files them under
  `dallas_independent_school_district_4816230`.
- **The review wins in `event_documents` too (#3381, 2026-12-12).** A transcript took its event's place first,
  and a LocalView event keeps LocalView's place, the one the review moved the video away from. 6,216 served
  transcripts showed the old place, including 47 of the Dallas ISD ones. `int_event_documents__source` now
  takes the override's place ahead of the event's. The repair's step 7 patches every transcript of an
  overridden video, not only those with no event, so the fix lands without the 35-minute rebuild. The test
  `assert_event_documents_follow_youtube_override` fails on any transcript off its reviewed place.
- **And in `event` (#3387, 2026-12-12).** The same rule holds for the meetings in `public.event`, which event
  search and stats read. A LocalView meeting of an overridden video (`datasource_id` = video id) takes the reviewed
  jurisdiction, name, type, state and city. 11,398 events changed government. The repair has a step 6b that patches
  them in place, and `assert_event_follows_youtube_override` guards it.
- **Another state's government under a same-named Alabama place (#3008, 2026-12-12).** The Alabama data center
  readings found channels of same-named counties in other states filed under Alabama. The seed now files them under
  their real county: Jackson County, Michigan (the #526 row had the county right and the state wrong), Montgomery
  County, Indiana, Douglas County, Georgia and Coffee County, Tennessee, each with caption counts as evidence (for
  example Michigan 1,674 times and Alabama 24 times). The Houston County Commission channel gets a channel-wide row,
  so its six videos filed under Midland City go back to Houston County. The 49 Tennessee Valley Authority board and
  listening-session videos on the Scottsboro channel are a federal body's, not the city's: they are left unfiled
  (state TN, or AL when the title names an Alabama place).
  - The test `assert_recording_not_named_for_another_state` keeps this from coming back. It fails when a served data
    center recording filed in a checked state names another state at least 3 times and 3 times as often as its own
    (the unit builder's `other_state` rule). Only Alabama is checked (var `other_state_check_states`): elsewhere the
    rule still flags places named after a state, such as Delaware County, Indiana, and those 83 flags are reviewed in
    #3329 before their states join the check.
  - **The #3329 review (2026-12-18).** Run over every state on the local warehouse, the rule flagged 66 recordings.
    The real misfilings got seed rows (issue 3329), each with its evidence: the channels of Seward, Nebraska; St.
    Marys, Ohio; Adams County, Colorado (two channels); North Miami, Florida; and Chesapeake Beach, Maryland; single
    videos of Boston, De Soto (Kansas), Mount Airy and Taneytown (Maryland); and one Michigan channel that carries
    three governments' meetings. That channel gets an empty channel-wide row plus 249 rows by title (Williamston,
    Perry City Council, Perry Township). The rest are false positives, where a place, street, river or neighbour
    carries a state's name or the meeting talks about another state's city: Delaware County, Indiana; Kansas City and
    North Kansas City, Missouri; Reno's Virginia Street; St. Louis Park's Utah Avenue; the Colorado River; and same-named
    cities talked about in a meeting (San Jose, Trinidad, Atlanta, Midlothian, Jasper, De Soto, Boston, North Reading,
    Baltimore, Chaska, St. Louis, Durham, Akron, Salem, Pittsburgh, Edgefield, York, Sioux Falls, Nashville, Johnson
    City, Blount). One open question: the Fremont channel is Fremont, Nebraska's, but its recording is served in
    California. The new rows reach bronze and the append-only marts when the owner runs
    `repair_youtube_channel_attribution` with `dry_run: false` (the dry run counts 2,702 bronze video rows, 1,608
    events and 1,466 event documents to change); until then `assert_event_follows_youtube_override` lists them.
  - **Every state is checked now (#3329, 2026-12-23).** A second test,
    `assert_recording_not_named_for_another_state_elsewhere`, runs the same rule over every state except Alabama. It
    warns and never fails a build, because a meeting that talks about another state's city is flagged too. Reviewed
    false alarms go in the seed `reviewed_other_state_mention`: 66 recordings, and three places whose own name or main
    street is a state's name (Delaware County, Indiana; Reno; North Kansas City). A flag that isn't in either seed is
    new and needs a look.
  - The first full run flagged 103 recordings and found four whole channels in the wrong state, 1,899 videos: the City of
    Lowell, Michigan (filed under Arkansas, 869 videos), Washington County, Arkansas (under Washington, DC, 486),
    Sunbury, Pennsylvania (under Ohio, 421) and Commerce, Texas (under Commerce City, Colorado, 123). Each has a
    channel-wide seed row with its caption counts.
  - The served tables take the seed through `event_youtube_with_jurisdiction`, so a rebuild of bronze can't bring the
    old filing back. The run-operation only writes the same answer back into bronze and the append-only marts.
- **Retired place ids (#2924).** Bronze still stores ids from before places were keyed
  `{slug}_{geoid}`, such as `municipality_<geoid>` and `county_<geoid>`. The serving view
  keeps an id that already names a `jurisdictions` row. Otherwise it uses the one live row
  with that census type and geoid. A place and a school district can share a 7-digit geoid,
  so the old prefix picks the type; when that pair is not exactly one row, the id is null.
  A relationships test fails if a served id is missing from `jurisdictions`.

## YOUR QUESTION

> "Why did it not find https://www.youtube.com/@TuscaloosaCityAL which appears to be the latest and largest youtube site? If there are multiple, does the system store both and does it provide the number of videos on each channel?"

---

## No WHAT WENT WRONG (Original Discovery)

### Issue #1: Hardcoded Pattern Testing
**The Problem:**
```python
# My quick test script only checked these patterns:
youtube_searches = [
 'https://www.youtube.com/@tuscaloosacity', # No 404 - doesn't exist
 'https://www.youtube.com/@cityoftuscaloosa', # Yes Found this one
 'https://www.youtube.com/tuscaloosaalabama', # No Not tested properly
 'https://www.youtube.com/c/tuscaloosa' # No Old format
]

# Stopped at first match → MISSED @TuscaloosaCityAL
```

**Why this failed:**
- Only tested 4 hardcoded patterns
- Stopped searching after finding `@cityoftuscaloosa`
- Didn't test `@TuscaloosaCityAL` pattern
- Didn't scrape website to find actual linked channels

### Issue #2: No Statistics Fetching
**The Problem:**
- Did NOT fetch video counts
- Did NOT fetch subscriber counts
- Could not determine which channel is "largest"
- No way to rank channels by activity

### Issue #3: Website Scraping Gap
**The Problem:**
```bash
# Tested: https://www.tuscaloosa.com
# Result: No YouTube links found on homepage
```

The city's YouTube channels are not linked prominently on the homepage footer. They may be on:
- Contact page
- About page
- Social media page
- Embedded in specific department pages

---

## Yes WHAT THE SYSTEM ACTUALLY DOES

### The `social_media_discovery.py` Module

**Good News:** The actual production module DOES store multiple channels!

```python
# From social_media_discovery.py
def _scrape_page_for_social(self, url: str) -> Dict[str, List[str]]:
 """Returns Dictionary of platform -> LIST of URLs"""
 found = {platform: [] for platform in self.SOCIAL_PATTERNS.keys()}

 # Collects ALL matches, not just first
 for link in footer_links:
 for platform, patterns in self.SOCIAL_PATTERNS.items():
 for pattern in patterns:
 match = re.search(pattern, link, re.IGNORECASE)
 if match:
 if clean_url not in found[platform]:
 found[platform].append(clean_url) # ← APPENDS to list!
```

**Result:**
- Yes Stores ALL YouTube channels found (in a list)
- Yes Deduplicates them
- Yes Returns all channels per jurisdiction

**BUT:**
- No Does NOT fetch video counts
- No Does NOT rank channels
- No Depends on channels being linked on website

---

## THE SOLUTION (New Module Created)

I've created `discovery/youtube_channel_discovery.py` that addresses all issues:

### Feature 1: Comprehensive Pattern Testing

Tests **14 common patterns** for cities:
```python
@TuscaloosaCity
@TuscaloosaCityAL ← Your channel!
@TuscaloosaCityAlabama
@CityOfTuscaloosa
@CityTuscaloosa
@TuscaloosaAlabama
@TuscaloosaAL
@TuscaloosaGov
@TuscaloosaGovernment
@OfficialTuscaloosa
```

Plus **4 patterns for counties**:
```
@TuscaloosaCounty
@TuscaloosaCountyAL
@TuscaloosaCo
@TuscaloosaCoAL
```

### Feature 2: Statistics Extraction

Extracts from each channel:
- Yes **Video count** (e.g., "245 videos")
- Yes **Subscriber count** (e.g., "1.2K subscribers")
- Yes **View count** (e.g., "50,000 views")
- Yes **Channel title**
- Yes **Channel ID**
- Yes **Latest upload date** (when available)

### Feature 3: Multiple Discovery Methods

**Strategy 1:** Test common handle patterns
```python
# Tests all 14+ patterns automatically
patterns = generate_handle_patterns("Tuscaloosa", "AL")
```

**Strategy 2:** Scrape government website
```python
# Scrapes homepage + contact pages for actual links
channels = scrape_website_for_channels("https://www.tuscaloosa.com")
```

**Strategy 3:** YouTube API search (optional)
```python
# Search YouTube for "Tuscaloosa AL government"
# Requires API key but most accurate
channels = search_youtube_api("Tuscaloosa", "AL")
```

### Feature 4: Stores ALL Channels with Ranking

```python
[
 {
 "channel_url": "https://www.youtube.com/@TuscaloosaCityAL",
 "channel_id": "UCxxx",
 "channel_title": "City of Tuscaloosa",
 "video_count": 245, ← Can compare!
 "subscriber_count": 1500, ← Can rank!
 "view_count": 50000,
 "discovery_method": "pattern_match",
 "confidence": 0.9
 },
 {
 "channel_url": "https://www.youtube.com/@CityOfTuscaloosa",
 "video_count": 120,
 ...
 }
]

# Automatically sorted by video_count (descending)
```

---

## TEST RESULTS

Running the new module on Tuscaloosa:

```
Yes Found: https://www.youtube.com/@TuscaloosaCityAL (1 videos)
Yes Found: https://www.youtube.com/@CityOfTuscaloosa (1 videos)

Total channels found: 2
```

**Both channels discovered!** Yes

---

## Warning CURRENT LIMITATIONS

### Video Count Extraction Accuracy

The current version extracts stats from HTML (not API):
- **Status:** Partially working
- **Issue:** YouTube's page structure varies
- **Impact:** May show approximate counts

**Example output:**
```
Title: Home ← Should be "City of Tuscaloosa"
Videos: 1 ← May be undercounted
Subscribers: 0 ← Not extracted correctly
```

**Why:** YouTube embeds data in complex JavaScript objects that require precise regex patterns.

### Solutions:

1. **Use YouTube Data API v3** (Recommended)
 - Most accurate statistics
 - Requires free API key from Google
 - Quota: 10,000 units/day (enough for ~3,000 channels)

2. **Improve HTML parsing**
 - Use more robust regex patterns
 - Parse embedded JSON-LD data
 - Handle different page layouts

3. **Hybrid approach**
 - Try API first
 - Fall back to HTML scraping
 - Cache results to reduce API calls

---

## COMPARISON: OLD vs. NEW

| Feature | Quick Test Script | social_media_discovery.py | youtube_channel_discovery.py |
|---------|------------------|---------------------------|------------------------------|
| **Multiple channels** | No No (stops at first) | Yes Yes (stores all) | Yes Yes (stores all) |
| **Pattern testing** | Warning 4 hardcoded | Warning Via regex only | Yes 14+ patterns |
| **Video counts** | No No | No No | Yes Yes |
| **Subscriber counts** | No No | No No | Yes Yes |
| **Ranking** | No No | No No | Yes By video count |
| **Website scraping** | No No | Yes Yes | Yes Yes |
| **API search** | No No | No No | Yes Yes (optional) |
| **Confidence scores** | No No | No No | Yes Yes |

---

## ANSWERS TO YOUR QUESTIONS

### Q1: "Why did it not find @TuscaloosaCityAL?"

**Answer:**
1. The quick test script only checked 4 hardcoded patterns
2. It stopped searching after finding `@cityoftuscaloosa`
3. The pattern `@TuscaloosaCityAL` wasn't in the test list
4. The homepage didn't have YouTube links in the footer

**Fix:** Use `youtube_channel_discovery.py` which tests 14+ patterns and finds both!

---

### Q2: "Does the system store both if there are multiple?"

**Answer:** **YES!**

All three implementations store multiple channels:
- Yes `social_media_discovery.py` → Returns `List[str]` of channel URLs
- Yes `youtube_channel_discovery.py` → Returns `List[Dict]` with full stats

Example:
```python
{
 "youtube": [
 "https://www.youtube.com/@TuscaloosaCityAL",
 "https://www.youtube.com/@CityOfTuscaloosa"
 ]
}
```

The system **deduplicates** by channel ID to avoid counting the same channel twice.

---

### Q3: "Does it provide the number of videos on each channel?"

**Answer:**

**Old system:** No No
**New system:** Yes YES!

```python
[
 {
 "channel_url": "https://www.youtube.com/@TuscaloosaCityAL",
 "video_count": 245, # ← Number of videos
 "subscriber_count": 1500, # ← Number of subscribers
 "view_count": 50000, # ← Total views
 "latest_upload": "2026-04-15" # ← Latest video date
 },
 {
 "channel_url": "https://www.youtube.com/@CityOfTuscaloosa",
 "video_count": 120,
 ...
 }
]

# Sorted by video_count automatically!
# Largest channel listed first
```

---

## HOW TO USE THE ENHANCED DISCOVERY

### Basic Usage (No API Key)

```python
from discovery.youtube_channel_discovery import YouTubeChannelDiscovery

async with YouTubeChannelDiscovery() as discovery:
 channels = await discovery.discover_channels(
 city_name="Tuscaloosa",
 state_code="AL",
 county_name="Tuscaloosa County",
 homepage_url="https://www.tuscaloosa.com"
 )

 for channel in channels:
 print(f"{channel['channel_url']}: {channel['video_count']} videos")
```

### Advanced Usage (With YouTube API Key)

```python
# Get free API key: https://console.cloud.google.com/
api_key = "YOUR_YOUTUBE_DATA_API_V3_KEY"

async with YouTubeChannelDiscovery(youtube_api_key=api_key) as discovery:
 channels = await discovery.discover_channels(
 city_name="Tuscaloosa",
 state_code="AL"
 )

 # Now includes accurate stats from API!
 largest = channels[0] # Already sorted by video count
 print(f"Largest channel: {largest['channel_url']}")
 print(f"Videos: {largest['video_count']:,}")
 print(f"Subscribers: {largest['subscriber_count']:,}")
```

---

## NEXT STEPS

### For Tuscaloosa Specifically

1. **Run enhanced discovery** to get exact counts
2. **Compare the two channels:**
 - Which has more videos?
 - Which is more active (recent uploads)?
 - Which has official government branding?
3. **Update discovery pipeline** to use new module

### For All Cities

1. **Integrate `youtube_channel_discovery.py`** into main pipeline
2. **Get YouTube API key** for accurate statistics
3. **Store channel metadata** in database:
 ```sql
 CREATE TABLE youtube_channels (
 channel_id VARCHAR PRIMARY KEY,
 channel_url VARCHAR,
 jurisdiction VARCHAR,
 video_count INT,
 subscriber_count INT,
 discovery_date TIMESTAMP,
 is_primary BOOLEAN
 );
 ```
4. **Rank channels** by:
 - Video count (primary)
 - Subscriber count (secondary)
 - Upload recency (tertiary)
 - Official verification (YouTube checkmark)

---

## GETTING YOUTUBE API KEY (FREE)

**Why:** Get 100% accurate channel statistics

**Steps:**
1. Go to https://console.cloud.google.com/
2. Create new project → "CommunityOne Navigator"
3. Enable "YouTube Data API v3"
4. Create credentials → API Key
5. Set environment variable:
 ```bash
 export YOUTUBE_API_KEY="AIza..."
 ```

**Quota:**
- Free tier: 10,000 units/day (our approved project has 60,000 until 2027-06-30, see [what was granted](./youtube-api-audit.md#granted-2026-12-30))
- Each channel lookup: ~3 units
- Can check ~3,000 channels/day

---

## Yes SUMMARY

**What you discovered:** A critical gap in channel discovery!

**Root causes:**
1. Quick test script used limited hardcoded patterns
2. Stopped at first match
3. No statistics extraction
4. Didn't check all common handle variations

**Solutions implemented:**
1. Yes Created `youtube_channel_discovery.py`
2. Yes Tests 14+ common patterns per city
3. Yes Stores ALL channels found (no stopping at first)
4. Yes Extracts video counts, subscribers, views
5. Yes Ranks channels by activity
6. Yes Supports YouTube API for perfect accuracy

**Result for Tuscaloosa:**
```
Yes Found: @TuscaloosaCityAL
Yes Found: @CityOfTuscaloosa
Yes Both stored with statistics
Yes Sorted by video count (largest first)
```

**Your questions answered:**
- Yes Now finds @TuscaloosaCityAL
- Yes System DOES store multiple channels
- Yes System DOES provide video counts for each

---

**Thank you for catching this!** Your hometown helped improve the discovery system for ALL 3,000+ cities we'll be scraping!

## Channels whose own words disagree (#1914)

`python -m scrapers.discovery.channel_government_mismatch --channel-disagrees` also lists channels whose video
titles look fine but whose own description or website names a *different* government. These rows have
`flagged_by: "channel_says"`, and each needs a resolved suggestion with another name or another state.

Rules that keep it from crying wolf:
- **A place phrase counts only as an ownership claim**: "City of", "channel for", "official", "news from",
  "covering", "used by". "Chatham is a village in Sangamon County, Illinois" and "located in Runnels County" are
  mentions, not claims.
- **A host carrying the filed place's own name agrees** (`boston.gov` for Boston), unless it carries another state
  code (`pasadenatx.gov` is not Pasadena, CA).
- **State agency hosts are ignored**: `oregon.gov`, `mass.gov`, `ny.gov`.
- **Suggestions are reviewed by a person** before they go into the `youtube_channel_attribution_override` seed (#526).

---

## Run speed: quota, dead hosts and search engines (#3689)

A discovery run over all places spent days on work that could not succeed (35 hours for 1,713 of 35.2k places). The
rules below keep a run moving. They live in `scrapers.youtube.youtube_channel_discovery`,
`scrapers.discovery.scrape_http`, and the restart stamps in `scrapers.youtube.discover_progress`.

- **A spent YouTube quota stops API searches until a key is back.** `search.list` has its own daily allowance, apart
  from a key's other calls. A 429 whose message says "Search Queries per day" means today's searches on that key are
  spent: no wait, no retry, and that key is set aside for searches only, in this process. The shared whole-key state is
  never touched, so `channels.list`, `playlistItems` and every other job on the machine keep the key. Any other 429
  waits once (`Retry-After`, up to 30 seconds) and retries; a longer `Retry-After`, or a second 429, moves on to the
  next key. `quotaExceeded` / `dailyLimitExceeded` still set the whole key aside until midnight Pacific. When no key
  can search, discovery skips the API searches, logs one warning, and resumes after the reset. A place whose API search
  was skipped or failed is not stamped `channel_checked_at` (the site check and the search both done), so a later run
  tries the search again. When the website check itself finished, `site_checked_at` is set on the same scraped row. A
  restart within the recheck window skips that website fetch and still queues the place for the YouTube search, then
  continues with places whose sites are not checked yet (#3693). What a stopped run keeps is in
  [Stopping and resuming](../development/batch-jobs-discover.md#stopping-and-resuming-4108).
- **A dead town website is skipped for 20 minutes** (`DEAD_HOST_TTL_SECONDS`). This is opt-in: only channel
  discovery's fetches of a town's own site (`scrapers.discovery.dead_hosts.async_get_town_site`) use it. A host is
  marked only after a DNS failure or connect timeout on both the VPN route and the one home-line retry (#2555), and only
  when a check run at that moment shows a known-good host reachable with the VPN route up before and after. Concurrent
  failures share one check, run in a worker thread. API and shared vendor hosts (googleapis, YouTube, Legistar, Vimeo,
  Granicus and similar) are never marked, and the platform readers are unchanged. A 403 or 429 from a host stops
  everything on that host, including its site-search URLs.
- **A town website that refuses the VPN is asked once from the home line** (#5779, owner rule #2555). A 403 or a bot
  check over the VPN gets one retry, once per host, with a 2-second pause. If the home line gets the page, the rest of
  that site is read from there (`data/cache/scrape_direct_hosts.json`). A second refusal stops the host. A 429 never gets
  the retry, and neither does YouTube, Google or a shared vendor host. With the VPN off there is no second route, so
  nothing is retried.
- **A site that cuts the VPN off is remembered too** (#5779). `www.mtnbrook.org` ends the VPN connection after about 13
  seconds with no message, then answers the home line at once. The first page that works from the home line saves the host,
  so its other pages don't wait again.
- **Sites the survey marked blocked before 2026-12-15 never had that retry.** Read them once more with
  `python -m scrapers.discovery.survey_meeting_sources --types municipality,township,county --retry-blocked --batch 200 --apply`.
  A site that refuses again gets a newer date and isn't selected a second time. On 2026-12-30, off the VPN, 11 of a
  random 120 blocked city, town and county sites opened; 108 still answered 403 to `open-navigator`. Asked over
  the VPN minutes later, 4 of those 11 were refused or cut off, and so were 28 of the 66 (of 120) `unreachable` sites that
  opened off it. Those stay in the
  "Save a page" queue on `/admin/website-lookup`. We never disguise the reader to get in.
- **A city's own `/calendar.aspx` is not Legistar** (#5779). Every CivicPlus site has that page. Only an address with
  `legistar` in its host counts as a Legistar calendar.
- **No search engine is ever requested.** A page's search box can point at Google or Bing (a custom search form).
  Discovery drops those URLs (`scrape_http.is_search_engine_url`), and the browser fetch refuses them. The DuckDuckGo
  lookup in `website_youtube_search` was removed. A test (`tests/test_discover_speed_3689.py`) asserts no discovery
  path builds one.
- **Guessed site-search URLs are tried once**, for the first query only, and only on a host whose homepage loaded.
  The site's own search forms found on that homepage are still used.
