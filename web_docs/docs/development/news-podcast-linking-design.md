---
sidebar_position: 65
title: News and podcasts linked to topics, decisions, bills and officials
description: Design for scanning local news and podcasts legally and for free, and linking each item to a place, topic, meeting decision, state bill and public official (#1667).
---

# News and podcasts linked to topics, decisions, bills and officials

**Status:** proposed on December 3, 2026 ([#1667](https://github.com/getcommunityone/open-navigator/issues/1667))
and approved by the owner the same day, with two additions
([#1670](https://github.com/getcommunityone/open-navigator/issues/1670)): we transcribe high-value podcast episodes
ourselves ([Podcast transcripts](#podcast-transcripts)), and we keep the YouTube and government links found inside
items ([Links as leads](#links-as-leads)). Built so far: the GDELT bulk loader of step 1
([#1672](https://github.com/getcommunityone/open-navigator/issues/1672)), which now runs every night
([#1682](https://github.com/getcommunityone/open-navigator/issues/1682)), and the news sitemap loader with the
`news_outlet` seed ([#1683](https://github.com/getcommunityone/open-navigator/issues/1683), see
[News sitemap loader](#news-sitemap-loader)). Nothing on this page is served yet.

Local news and podcasts say which civic questions matter in a place, and they name the meetings, companies, bills
and officials involved. Today only the data center pages read news, through a loader and tables built for that one
topic ([Company-hosted data center meetings](./data-center-community-meetings.md)). Its search source fails
([#542](https://github.com/getcommunityone/open-navigator/issues/542)), podcasts aren't read, and an item can't be
tied to the record it is about.

This design makes news a shared source. Each item is landed once and linked to records the site already holds: a
place, a topic, a company, a state bill, a public official, a meeting and its decisions. Data centers are the first
topic; the other curated topics use the same tables.

## What a reader gets

An "In the news" block on topic, place, decision, bill and official pages. Each card shows:

- the outlet, the date and the headline, which links to the publisher's page (we never host the article or episode);
- one passage quoted from the item, with the matched words marked;
- why the item is linked (for example "names HB 288" or "names this meeting's date");
- for a podcast, the time in the episode.

## Rules every loader obeys

These restate [Privacy and data ethics](./privacy-and-data-ethics.md) for this source.

- **Facts, a quote and a link.** We store the URL, headline, outlet, date, the publisher's own summary, and only
  the whole sentences that matched a tracked term. We never store a full article or a publisher's transcript, and
  we never serve a full transcript of any kind. `raw` keeps named metadata fields only: a feed's full-text fields
  (`content`, `content:encoded`, a long `description`) are dropped before landing. The one full text we keep is our
  own transcript of a podcast episode, which stays in bronze ([Podcast transcripts](#podcast-transcripts)).
- **Publisher channels only.** RSS and Atom feeds, news sitemaps, podcast feeds and documented APIs. No search
  engine result pages.
- **robots.txt and terms, per host.** No login, no paywall, no CAPTCHA. A 403 or 429 means stop. Where terms
  forbid automated collection, an editor adds the link by hand. americansentiment.com and prophecygov.com are never
  fetched.
- **We identify as `open-navigator`**, with no personal details in the User-Agent.
- **Officials only.** An item is linked to a person only when that person is a public official in
  `person_government`. Nobody else named in an item is extracted, linked or tagged.
- **Private names are shortened, and a passage that may still hold one is withheld.** A served passage goes
  through the two redaction passes a meeting excerpt does: the `redact_person_names` macro on the stored copy and
  `core_lib.privacy.NameRedactor` in the API, with the linked officials kept. Both are heuristics built for speech.
  The macro acts only after a cue ("my name is", "Mr."), and `NameRedactor` shortens a bare name only when its
  first name is on the given-name list. News writes "resident Jane Smith said" with no cue. So dbt also sets
  `is_servable` on each passage ([Passage gate](#passage-gate)). A passage that fails is kept for matching and
  never served.
- **Students and minors are never named.** An item tied to a school district is redacted in the redactor's school
  mode, and any passage of it that names a person other than a linked official fails the gate.
- **Every link keeps its source.** Each link row carries the item's URL and the exact text that made the match.

## Sources

| Source | What it gives | Cost | State |
|---|---|---|---|
| News sitemaps | Headline, date and URL for an outlet's last two days, found from the `Sitemap:` lines of its robots.txt | Free | New |
| Local RSS and Atom feeds | Headline, summary, URL (`local_news_feeds.csv`) | Free | Exists |
| Company press feeds | Releases from tracked companies | Free | Exists |
| GDELT bulk files | URL, outlet, page title, organizations and geocoded places, every 15 minutes, as plain downloads | Free | New, replaces the GDELT search API |
| Media Cloud | URL, headline, date and outlet for a keyword, within its state and local collections | Free key | New, optional |
| Podcast Index | Finds shows by keyword and place | Free key | New |
| Podcast RSS | Episode title, show notes, audio URL, and the publisher's transcript where the feed links one | Free | New |
| YouTube Data API | Video title, channel, description | Free quota | Exists |
| Our own transcripts | Timed text of high-value podcast episodes | CPU time | New |

GDELT's bulk files are about 340 MB a day zipped, 1 GB unzipped ([Probe results](#probe-results)).
`python -m ingestion.news.gdelt_gkg` streams each file and keeps a row only when both hold:

- its page title or URL says a keyword of a curated topic, as a whole word;
- it is likely a US story: it names a US place, or it names no place at all and its host is not under another
  country's domain. A row that names only foreign places is dropped.

Everything else is discarded, and nothing unmatched is written to disk. From a kept row we store the URL, title,
outlet, US places and organization names. We do not read its person names, quotations or tone scores.

A dropped connection is tried once more after a pause (#1684). A 403 or 429 stops the run at once. Either way the
files already read stay landed, and the next run reads the rest.

The loader runs every night as step 2b of the [nightly crawl](./nightly-crawl.md), with `--resume` (#1682):

- It reads every file that is not in its file log yet, oldest first. It starts one day before the newest file
  landed, not just after it, so a file that an earlier run could not read is asked for again. Files already
  landed are skipped without a request. With an empty log it reads the last day. A file that cannot be read
  (a broken zip, broken compressed data) is skipped and never stops the run: a run reads oldest first, so a file
  that stopped it would stop every later run at the same place.
- It stops one hour (four files) behind the newest file GDELT lists. GDELT lists a file before the file can be
  fetched, and an early request gets a "not found" that Google's servers then repeat for up to an hour. `--last`
  and `--since` stop there too; `--lag-files 0` turns it off.
- One run reads at most four days of files (`--max-files`, 384) and says how many it left, so a long gap is caught
  up over a few nights and never in one long run.
- A failure of this step is reported and does not stop the meeting crawl.

When a loader reads a feed summary, show notes or a matched article page, it also keeps the links to YouTube,
government sites and court records that the item contains ([Links as leads](#links-as-leads)).

Outlets that publish under a Creative Commons licence (States Newsroom's state sites, ProPublica, The Conversation)
get a `license` value on their outlet row. The first build treats them like every other outlet.

## Tables

All loaders live in `packages/ingestion/src/ingestion/news/` and run as `python -m ingestion.news.<module>`
(`sitemaps`, `gdelt_gkg`, `podcasts`, `podcast_transcribe`, `mediacloud`). Matching is dbt only.

### Landed by the loaders

| Table | One row per | Key | Columns |
|---|---|---|---|
| `bronze.bronze_news_item` | source and URL | `news_item_id` (md5 of `source` and `url`, as today) | `source`, `media_type`, `outlet_key`, `url`, `title`, `publisher`, `published_at`, `snippet`, `language`, `audio_url`, `transcript_url`, `raw`, `first_seen_at`, `last_seen_at` |
| `bronze.bronze_news_item_passage` | kept passage | `news_item_passage_id` | `news_item_id`, `passage_index`, `passage`, `start_seconds`, `passage_source` |
| `bronze.bronze_news_item_link` | item and linked URL | `news_item_link_id` | `news_item_id`, `url`, `host`, `link_kind`, `anchor_text`, `video_id` |
| `bronze.bronze_podcast_transcript` | transcribed episode | `news_item_id` | `segments` (start, end, text), `model`, `audio_seconds`, `transcribed_at` |
| seed `news_outlet.csv` | outlet | `outlet_key` | `outlet_name`, `website_url`, `outlet_type`, `state_code`, `home_jurisdiction_id`, `license`, robots check columns, `transcribe`, `transcript_rights`, `rights_checked_on`, `rights_source_url` |

`media_type` is `article`, `press_release`, `podcast_episode` or `video`. `passage_source` is `article_page`,
`show_notes`, `publisher_transcript` or `own_transcript`. `local_news_feeds.csv` gains `outlet_key` and `feed_kind`
(`rss`, `news_sitemap`, `podcast_rss`).

`stg_news_item` unions the new table with `bronze.bronze_data_center_news_item`, so nothing already landed is
fetched again. The data center marts keep reading their own table until they are repointed.

### Served from `public`

Every mart declares its primary key and foreign keys as dbt constraints, and carries `state_code` and `state`.

| Mart | One row per | Primary key | Foreign keys |
|---|---|---|---|
| `news_outlet` | outlet | `outlet_key` | `home_jurisdiction_id` to `jurisdictions` |
| `news_item` | canonical URL | `news_item_id` | `outlet_key` to `news_outlet` |
| `news_item_passage` | kept passage | `news_item_passage_id` | `news_item_id` to `news_item` |
| `news_item_jurisdiction` | item and place | `news_item_jurisdiction_id` | `news_item`, `jurisdictions` |
| `news_item_topic` | item and topic | `news_item_topic_id` | `news_item`, `civicsearch_topic` |
| `news_item_organization` | item and company | `news_item_organization_id` | `news_item`, `mdm_organization` |
| `news_item_bill` | item and bill | `news_item_bill_id` | `news_item`, `bills` |
| `news_item_person` | item and official | `news_item_person_id` | `news_item`, `person_government` |
| `news_item_meeting` | item and meeting | `news_item_meeting_id` | `news_item`, `event_meeting` |
| `news_item_decision` | item and decision | `news_item_decision_id` | `news_item`, `event_meeting` |

`news_item` collapses the bronze rows that share a URL and lists the sources that found it. Every link mart carries
`match_method` or `match_basis`, `match_text` (the exact words matched) and `news_item_passage_id` (the passage to
quote; null when the match is in the headline). `news_item_decision` carries `event_decision_id` without a foreign
key, because `event_decision` is partitioned with a two-column key. It gets a `relationships` test at `warn`
severity instead, as `decision_company_mention` does.

`news_item_link` (one row per item and linked URL, key `news_item_link_id`, foreign keys to `news_item`,
`jurisdictions` and `event_meeting`) is built in gold only. Its rows are leads for our crawls, not something pages
show.

### News links per place and topic (#3094)

The owner (10 December 2026): the related news links, and how many exist, matter more than summaries. Two gold marts
count them from what the GDELT pull already lands, at no model cost:

| Mart | One row per | Primary key | Foreign keys |
|---|---|---|---|
| `news_place_topic_item` | place, topic and story | (`jurisdiction_id`, `topic_slug`, `news_item_id`) | `jurisdictions`, `news_item` |
| `news_place_topic` | place and topic | (`jurisdiction_id`, `topic_slug`) | `jurisdictions` |

- **Place:** `news_item_jurisdiction` (rule `gdelt_place`). **Topic:** a keyword of the topic in the story's title or
  URL (`news_item.topic_query_ids`, from `curated_topics.csv`). The GDELT pull already matches every curated topic
  with keywords, all eight published topics included, so no loader change was needed.
- **Window:** stories whose `story_at` (published, else first seen) is in the last 12 months, as of the build.
- **A size, not a trend.** `news_count` grows with every pull, so it is never compared across periods or places
  (CLAUDE.md "Trends Are Shares").
- **What it misses:** small local papers GDELT doesn't index. The Google News paste (#3199) fills some of that.
- **Next on #3094:** serve both through `public` with the news gate (stories about a death are held back), the route
  `GET /api/news/place-topic?jurisdiction_id=&topic_slug=&limit=`, "N news stories" in the topic map's place panel,
  and the per-meeting links (meeting date to 7 days after).

### Passage gate

Matching reads the landed text in the staging and intermediate layers, which are never served. The marts hold the
served copy.

1. Links are made on the landed text. `match_text` is the tracked term that matched: a topic keyword, a bill
   identifier, a company term, a place name or a linked official's name. It never holds a private name.
2. `news_item_passage.passage` is the passage after `redact_person_names`.
3. `news_item_passage.is_servable` is false when the passage has a capitalised word pair next to an attribution
   word ("said", "says", "told", "asked", "resident", "neighbor", "parent", "according to"), unless that pair is a
   linked official, a name on the reviewed public-figure seed, or a matched company or place.
4. The API serves only passages with `is_servable`, through `NameRedactor`.

The gate is tuned on known answers written the way news writes names. Until those tests pass, no passage is served.

## How each link is made

No model reads the text. Each rule reuses a matcher the warehouse already runs on transcripts, decisions or bills,
with the same thresholds, so a news item and a meeting land on the same key by the same test.

**Place** (`news_item_jurisdiction`). States considered are the outlet's state, or the states the text names when
the outlet has none.

- `body_named`: the text names a governing body with its place ("Bessemer City Council").
- `place_named`: the text names a city or county in a considered state. "X County" links the county and a bare name
  links the municipality. The whole name must match, never part of it.
- `government_link`: the item links a page on a jurisdiction's own site (the host of `jurisdictions.website_url`).
  Shared vendor hosts on the domain denylist seed never tie an item to a place.
- `gdelt_place`: for a county, GDELT's place id equals `jurisdictions.ansicode`. For a city it does not, because
  GDELT gives the id of the populated place and the table holds the government's. A city is matched by its name
  within the county GDELT gives (`ADM2`, the state and county FIPS code).
- `outlet_home`: the outlet's home area, when nothing else matched. Pages word it "from an outlet covering this
  area", never as being about the place.

**Topic** (`news_item_topic`). Headline, summary and kept passages are searched.

- A curated topic matches on one hit of any of its `curated_topics.keywords` as a whole word, with an "s" or "es"
  plural allowed and the topic's dropped keywords excluded. This is the test `topic_legislation_bill` uses.
- A CivicSearch topic matches only on its multi-word phrases and needs two different phrases, the test
  `int_decision_topic` uses. News text is short, so few items will reach it; curated topics are the main path.

**Company** (`news_item_organization`). The `match_terms` of `topic_company`, as whole words.

**Bill** (`news_item_bill`). The identifier forms `meeting_bill_link` reads ("HB 288", "House Bill 288", "SB 79").
The bill is the one with that kind and number in the item's state, in a session of the publication year, else the
year before; a regular session beats a special one. An item tied to two states gets no bill link. Today the rule is
written inline in `meeting_bill_link`. Step 3 moves it into a macro both models call, and runs
`meeting_bill_link`'s tests before and after.

**Official** (`news_item_person`). The first and last name of a `person_government` row appears as whole words,
and one of these holds:

- `name_and_place`: the official's `jurisdiction_id` is one of the item's `body_named` or `place_named` places.
- `title_name_and_place`: the same, and the official's title stands before the name ("Mayor", "Commissioner").
- `title_name_and_state`: for a legislator, whose `jurisdiction_id` is null. The item's state is theirs and their
  title stands before the name ("Rep.", "Sen.").

A local official whose `jurisdiction_id` is null gets no link. Two officials with the same name among the
candidates give no link.

**Meeting** (`news_item_meeting`).

- `recording_link`: the item links the meeting's own video.
- `stated_date`: the item names the place or body, and a meeting date stated in its text equals a meeting date
  there. Dates are read only as stated, as in the company-meeting rule.
- `same_week`: same place, a shared topic, and a meeting in the seven days before publication.

**Decision** (`news_item_decision`). The decisions of a linked meeting that share a topic with the item, through
`int_decision_topic`. The link takes the meeting's `match_basis`.

## Links as leads

A story about a council vote often links the meeting video, the agenda or the city's own page. A link is a fact we
may keep, and it can point to a record we lack.

| `link_kind` | How it is recognised | What it feeds |
|---|---|---|
| `youtube_video` | A YouTube watch, share or embed URL; `video_id` is read from it | A known `video_id` makes the `recording_link` meeting match. An unknown one is a candidate recording for the meeting crawl |
| `youtube_channel` | A YouTube channel or handle URL | A candidate government channel for channel discovery |
| `government_page` | The host is a jurisdiction's `website_url` host, or ends in `.gov` | The `government_link` place match; a candidate agenda or meeting page |
| `government_document` | The same hosts, and the path ends in `.pdf`, `.doc` or `.docx` | A candidate agenda, minutes or application document |
| `court_record` | The host is CourtListener or a court's own site | A lead for the lawsuit step |

Candidates are leads only. They are listed for review and handed to the crawls that already exist (channel
discovery, meeting documents, [application links](./data-center-application-links.md)). Nothing is attached to a
meeting until that crawl confirms it, as with recording candidates today, and a channel is never tied to a
government by its name alone.

## News leads for the crawls

`news_place_lead` (#1784) lists the places that news headlines name and that our crawls may not cover. It is built
in `gold` only, not served from `public`. A nightly step hands the top of it to the crawl steps that already exist
(#1803, `python -m ingestion.news.crawl_leads`, step 3b of `nightly-crawl.md`):

- It takes at most `--max-places` places (default 10) with `meeting_stories > 0` and `lead_kind` `crawl` or
  `find_channel`: most meeting headlines first, `crawl` before `find_channel`, then most stories. A place handed off in
  the last 7 days is left out.
- For a `find_channel` place it first searches the place's own website for a YouTube channel
  (`rescan_homepage_channels --jurisdiction-id`, no YouTube request). A channel the site links becomes the place's
  primary; a guess from the name never does. Townships have no table to search and skip this.
- Then, as subprocesses, the catalog of the newest `--max-videos` videos (default 10), Jev's title screen, captions
  for the newest videos, and Jev's transcript screen. It adds no attachment rule of its own: the website search, the
  catalog's channel gate and Jev's title screen decide what belongs to a place. A `find_channel` place where no
  channel turns up ends `no_channel_found`. Captions come from the caption API only (#2023): yt-dlp's subtitle endpoint was blocked twice on the VPN while
  the caption API kept working, so a video with no API captions is left for the caption backfill.
- **It makes no Gemini call.** Only the two Jev screens spend money (about $0.042 per million input tokens), and the
  step stops when the night's Jev cost in `bronze.bronze_llm_call` reaches `--max-usd` (default 1.00).
- YouTube is reached only through the VPN, with the runner's 10 second caption delay. If `vpn_guard` fails, a child
  exits 5 or a block is reported, the YouTube steps stop for the night and nothing is retried.
- Each place gets one row in `bronze.bronze_news_crawl_lead_run` (`done`, `no_channel_found`, `stopped_vpn`,
  `stopped_blocked`, `stopped_cap` or `failed`). `done`, `no_channel_found` and `failed` keep a place out for 7 days; a
  `stopped_*` place is tried again the next night.

It is made from `news_item_jurisdiction` (rule `gdelt_place`, above) and counts only stories whose headline names
the place (`named_in_title`) from the last 30 days.

**Which headlines are about a meeting.** Jev reads each headline once and answers one question: does it report a
local government body considering, voting on or holding a meeting about something (#1803)? A crime report, a
lawsuit between private parties, state or federal action and a company announcement are a no.

- Jev is sent the headline and the outlet's name. Never the link, never the article.
- Before the first run the question was checked against 70 headlines labelled by hand (31 yes, 39 no; 10 more that
  a careful reader could take either way were left out). Jev agreed on all 70. The labels are in
  `packages/llm/src/llm/typesafe/gold/news_headline_gold.json`, with title hashes and no headline text; a test
  recomputes the result.
- A headline costs about 390 input tokens, so 1,000 headlines cost under 2 cents at $0.042 per million tokens.
- A story is read once. Rewording the question does not resend anything: applying a new wording to stories
  already read is `python -m llm.typesafe.screen_news_headlines --apply-new-wording`, which prints the count and
  the cost and sends nothing without `--yes`.
- For a story Jev has not read yet, the list falls back to a word list (seed `news_meeting_term`).
  `screened_stories` says how many of a place's stories Jev has read.

**Grain:** one row per `jurisdiction_id` (primary key, foreign key to `jurisdictions`).

**Columns:** `jurisdiction_name`, `state_code`, `state`, `stories` (headlines naming the place), `meeting_stories`
(of those, about a local government body acting), `screened_stories` (of those, read by Jev), `topic_query_ids`, `latest_story_title`, `latest_story_url`,
`latest_story_at`, `youtube_channels` (channels we know for the place), `videos_held`, `newest_video_date`
(never a future date) and `lead_kind`.

| `lead_kind` | Means | What a person does |
|---|---|---|
| `covered` | A video dated in the last 60 days | Nothing; the story may match a meeting we hold |
| `crawl` | We know a channel or hold older videos, but none dated in the last 60 days | Run the YouTube crawl for that place |
| `find_channel` | No channel known and no video held | Look for the government's channel and add it by hand to channel discovery |

A place can have videos but no known channel, because some videos landed without a channel id. Such a place is
`covered` or `crawl` by the date of its newest video, never `find_channel`.

How much the place rule reaches, on the first two days landed (December 3 and 4, 2026): 680 of 1,855 stories are
tied to at least one place, and 139 name it in the headline. Every county GDELT tagged matched by id. Of 1,459
city tags, 424 name something that is no city or town in that state (a neighbourhood, a campus, a region), and a
name that fits two governments in one county is dropped.

To read the list, newest meeting talk first:

```sql
select jurisdiction_name, state_code, stories, meeting_stories, lead_kind,
       latest_story_title, latest_story_url
from gold.news_place_lead
where lead_kind <> 'covered'
order by meeting_stories desc, stories desc;
```

## Podcast transcripts

**Decision (owner, December 3, 2026):** we transcribe high-value podcast episodes ourselves, where that is legal.

### Picking the shows

Shows are picked from the weekly Podcast Index database download, read locally and read-only, never by crawling
their API ([#1830](https://github.com/getcommunityone/open-navigator/issues/1830)). `python -m ingestion.news.podcasts
candidates` keeps live, English, non-duplicate shows with an episode in the last 90 days and gives each a `show_kind` by
fixed patterns (no model): `government` (a public meeting platform host, or a Government category with a council,
commission, board or "City/Town/County of" name), `local_news` (News category with a station call sign, paper or public
radio name) and `civic` (politics, local or civic terms, and state associations). Religion, spirituality and weather
shows are dropped. Priority runs government, then local news, then civic, newest episode first. A dry run is the
default; `--apply` upserts `bronze.bronze_podcast_show`. Jurisdiction matching is a later dbt step.

### Which shows, by rights

Each show on the outlet seed carries `transcript_rights`, with the date and URL of the check that set it.

| `transcript_rights` | When | Audio and transcript | What is served |
|---|---|---|---|
| `permitted` | Written permission from the publisher, an open licence, or a US federal government work | Downloaded and transcribed | Passages as the permission or licence allows, through the passage gate |
| `unstated` | Nothing found either way | Downloaded and transcribed for high-value episodes. The transcript stays in bronze and never reaches `public` or the Neon mirror | Facts and pointers now; quotes after a legal review (below) |
| `forbidden` | The terms, robots.txt or a licence tag forbid automated use, transcription or text mining | Never downloaded | Headline and link only |

### The `unstated` tier

This is our reading, not legal advice. Copying a work to build a search index, and showing only short excerpts
that point to the source, was held fair use for books (Authors Guild v. Google, 2015). For a broadcast monitoring
service, the trial court held the transcript search fair use and that ruling was not appealed; the appeals court
held in 2018 that letting clients watch ten-minute clips was not (Fox News v. TVEyes). We found no ruling about
podcast transcripts. The line we draw: finding and pointing is defensible, and delivering enough to replace
listening is not.

So for an `unstated` show:

- **Facts and pointers are used at once:** the links to topics, bills, officials, places and meetings, the time in
  the episode, and the link to the publisher's page.
- **Quotes wait.** No passage from an `unstated` transcript is served until a lawyer has confirmed this reading
  and the owner records it on this page. After that, a passage is at most two sentences, with at most three per
  episode.
- **A site built on transcripts uses `permitted` shows only.** A site or feature whose main content is other
  publishers' transcripts would deliver the work itself.
- **A publisher who asks is moved to `forbidden`,** and its transcripts and passages are deleted.

### Which episodes are high value

An episode is transcribed when all of these hold:

- its show has `transcribe` set on the outlet seed by an editor, and is not `forbidden`;
- its title or show notes already match a curated topic and a place or company we track, or the show is marked as
  covering one of our places;
- the run's budget allows it: newest first, up to `--max-hours` of audio per run.

`permitted` shows go first, then `unstated`.

### How

`python -m ingestion.news.podcast_transcribe` downloads the audio from the feed's enclosure URL to a temporary
file, transcribes it on CPU, lands timed segments in `bronze.bronze_podcast_transcript` and deletes the audio. Each
run is logged with `llm.usage.gpu.gpu_run` and device `cpu`. A GPU run needs the owner's yes for that run
([GPU compute decisions](./gpu-compute-decisions.md)). Speakers are not identified. dbt keeps as passages only the
sentences that match a tracked term, with `passage_source = 'own_transcript'` and `start_seconds`.

The owner asks the publishers of the top shows for written permission; nothing is sent automatically. A yes moves
the show to `permitted`.

## API and pages

`GET /api/news` takes `topic_id`, `state`, `city`, `jurisdiction_id`, `bill_uid`, `person_id`, `event_decision_id`,
`media_type`, `limit` and `offset`. Each item returns `news_item_id`, `media_type`, `url`, `title`, `publisher`,
`published_on`, `description` (the passage, highlighted by `ts_headline` as search results are), `start_seconds`,
`link_basis` and `license`. The response also returns `total` and `checked_through`, the date news was last read.

When the match is in a passage the gate withheld, `description` is null and `evidence_withheld` is true. The card
then says the match is in the article's text and shows no quote.

Pages read scope from the URL (`?state=&city=`) and show it in the scope label. A `same_week` link appears on topic
and place pages as "news from that week", never on a decision page as coverage of that decision.

## Tests

- pytest with recorded fixtures for the sitemap parser, the GDELT row filter and the podcast feed parser, and a
  check that no loader lands a feed's full-text field in `raw`.
- dbt tests on known answers: an item naming "HB 288" in an Alabama outlet links that session's bill; a name shared
  by two officials links neither; a bare city name never links its county.
- A dbt test, run in the intermediate layer on the landed text, that every `match_text` is found in its item.
- A dbt test that every served passage is the redacted form of one kept passage.
- Known answers for the passage gate and for `NameRedactor` on news phrasing: "resident Jane Smith said" is
  withheld, a linked mayor's name is kept, and a school district item names no one but officials.
- pytest for the link classifier: each `link_kind`, and a YouTube URL in each of its forms gives the same
  `video_id`.
- A dbt test that no passage with `passage_source = 'own_transcript'` from an `unstated` show is servable.

## Choices and reasons

- **One shared pipeline, not more data center tables.** There are 32 curated topics. Copying the data center loader
  per topic would copy its faults 32 times.
- **Rules, not a language model.** Rule matches are free, repeatable and checkable against known answers, and each
  one names the words that made it. A paid extraction pass would also need the full article text, which we don't
  keep. A cheap yes/no screen can be added later if rule matches prove too noisy.
- **Sentences, not articles.** Facts and short quotes are what the pages need, and they are what we may keep.
- **Officials only.** News names private residents far more often than meetings do. Linking only
  `person_government` rows keeps them out of the person pages.
- **Weak links are labelled and kept off decision pages.** A story from the same week on the same topic is useful
  on a topic page. Calling it coverage of one decision would be a guess.
- **Podcasts: the publisher's text first, our own transcripts for high-value shows.** Show notes and published
  transcripts need no audio download and no compute. The owner decided on December 3, 2026 to also transcribe
  high-value episodes, because what is said in an episode is rarely in its notes. Rights decide what is served.
- **Links are kept as leads, never as matches by themselves.** A linked video or agenda can show a meeting we lack,
  but only the crawl that fetches it can confirm what it is.
- **Bulk files, not the GDELT search API.** The search API answered 429 for hours from two networks (#542). The
  bulk files are plain downloads with no query limit.

## Order of work

Each step is its own issue and pull request.

1. Land: `bronze_news_item` with its passage and link tables, the `news_outlet` seed, the sitemap loader, and a
   recorded probe of the GDELT bulk files that settles #542.
2. Podcasts: Podcast Index discovery, feed reading, publisher transcripts, and the reviewed show list with its
   rights check. The owner sends permission requests for the top shows.
3. Our own transcription on CPU for listed shows, landing in bronze. It runs in the background from here on.
4. `news_item`, `news_item_passage` with the passage gate and its known answers, `news_item_link`, and the place,
   topic and company links.
5. The bill, official, meeting and decision links, with the bill rule moved from `meeting_bill_link` into a shared
   macro.
6. `GET /api/news` and the "In the news" block on topic and decision pages, then bill and official pages.
   Served so far (#1834): headlines only, on the topic stories' and the data center story's Overview. `news_story`
   (gold, served as `public.news_story`; one row per news item and topic, key `news_story_id`) holds a headline only
   when three gates pass in SQL, so a failing headline never reaches the published table: Jev's screen says a local
   government body acted; the headline contains a word of its topic, which the card marks; and the name gate (macro
   `news_gate`) fires no rule. The gate withholds a headline with an incident or person word (seed
   `news_withhold_terms`), a given name (seed `news_given_names`) that is not an official of the story's state or a
   public figure (a given-name word directly followed by County, Parish or Borough in a story whose state is
   known is a place name, not a person: "Walker County approves data center" passes, "John Walker arrested" does not;
   #3211, the same suffix rule in the macro and in `core_lib.privacy.news_gate`, no `jurisdictions` lookup). A city or
   town name is excused only when both hold (#3251): the given-name word, alone or joined with its neighbours, equals a
   city or town name of the story's state in `public.jurisdictions` (`jurisdiction_type` city or town, matched
   case-insensitively), and it sits in a place phrase, preceded by "city of" or "town of" (not "in": "in Jackson Smith's yard" names a person), or directly followed
   by city, council, commission, mayor, board, police, schools, planning, zoning or school board. "Jackson council approves data center" (MS)
   passes; "Jackson Smith speaks at council" and "Jackson Smith arrested" are withheld, and an unknown state is
   withheld. The macro joins `ref('jurisdictions')` by state; the API loads a state's names with one hourly cached query
   and passes them to `headline_withheld(..., place_names)`; core-lib never queries the database. Business and building
   names that hold a given name are a short reviewed list of exact phrases (seed `news_non_person_names`, the same list
   in `core_lib.privacy.news_gate`; #5295): only the words inside a matched phrase are excused, so "Rural King" passes
   and "John King" in the same headline is withheld. Holidays that hold a given name ("Christmas Eve", "New Year's Eve") are on the
   list too (#5928). A list was chosen over a broader rule because this is a privacy
   filter. The gate also withholds an initial before a space, mostly capitals, a school topic, or a non-http link. It is conservative and does not
   look for bare surnames, so a surname with no other cue can pass. `GET /api/news?topic=&state=&city=&limit=` runs the
   same rules again with the place's own officials, plus `NameRedactor`. On the 178 candidates of December 4, 2026, 135
   rows (119 distinct headlines) are served. The passage, bill, official and decision parts of this design are not served yet.
   **Coverage flag (#2674, 2026-12-15).** The response carries `topic_tracked`: true when `news_story` holds any story
   for the topic in any place, false when none ever has, and null when no topic was asked or the mart isn't published.
   The home News card shows "Not tracked for this topic yet." with no number when it is false, so a 0 never reads as
   "no news exists" for a topic whose news isn't tagged yet.
7. Later: Media Cloud; lawsuits confirmed in CourtListener; company facts confirmed in SEC EDGAR full-text search
   (its User-Agent needs a contact email, read from `OPEN_NAVIGATOR_CONTACT_EMAIL` in the environment and never
   committed or logged).

Steps 2 and 3 come early because permission replies and CPU hours take calendar time; the marts are built while
they run. Before step 6 serves these marts from the Neon mirror, step 4 measures their size against the Neon budget.

## Probe results

Read once on December 3, 2026, identified as `open-navigator` (#1672).

**GDELT bulk files** (one file, `20261204024500.gkg.csv.zip`):

- Three files are listed every 15 minutes. The GKG file was 3.6 MB zipped and 10.9 MB unzipped, with 812 rows of
  27 columns.
- Every row carried the page title. 436 named a US place. 409 listed a YouTube embed.
- 18 rows matched a curated topic. 8 named a US place, 6 named no place and came from US local outlets (a city
  council vote among them), and 4 named only foreign places. This is why the keep rule accepts a row with no place.
- The 14 kept rows carried 16 YouTube links: 2 videos and 14 channels. The channels are mostly the outlet's own, so
  a channel link from an outlet is not a government channel candidate by itself.
- A county's place id matched `jurisdictions.ansicode` (Cleveland County, Oklahoma: 1101801). A city's did not
  (Dallas: 1380944 from GDELT, 2410288 in the table).

**First day landed** (95 files, December 3, 03:30 UTC to December 4, 03:00 UTC):

- 113,807 rows seen and 1,529 kept, from 830 outlets. 868 of the kept rows named a US place.
- 220 said a data center keyword. Domestic violence (237), license plate readers (202), drugs and overdoses (178)
  and guns (177) were the other large topics.
- 135 YouTube video links with 59 different videos, 660 channel links and 210 other embeds. None of the 59
  videos matched an analyzed meeting (`event_meeting.video_id`).
- The two tables took 1.9 MB.
- GDELT's server dropped the connection twice in three runs, which is why the loader now tries once more.

**News sitemaps** (the 39 enabled hosts of `local_news_feeds.csv`):

- All 39 served robots.txt. 37 list a sitemap, and 21 list one with "news" in its URL.
- Of 12 of those read, 6 held headline entries directly and 6 were indexes that point to further sitemaps. The
  sitemap loader has to follow an index one level down.

## News sitemap loader

Built in #1683: `python -m ingestion.news.sitemaps` (`--dry-run`, `--outlet <outlet_key>`, `--max-outlets N`).

- **Which outlets.** Rows of the seed `news_outlet.csv` with a `website_url` and at least one enabled feed in
  `local_news_feeds.csv`. The seed has one row per outlet of the feed seed (47 outlets), keyed by `outlet_key`, a slug of
  the outlet name. `website_url` is the scheme and host of the outlet's feed. Columns nobody has checked yet are left
  blank: `outlet_type`, `home_jurisdiction_id`, `license`, the outlet-level robots check and the rights check.
  `transcribe` is `false`. `local_news_feeds.csv` gained `outlet_key` (a dbt `relationships` test to `news_outlet`)
  and `feed_kind` (`rss` on every row today). The RSS loader reads only `rss` rows.
- **What it reads.** The `Sitemap:` lines of the host's robots.txt, news ones first, at most 5. Then one level of
  sitemap index, at most 5 children, news ones first; an index inside an index is not followed. Gzipped sitemaps are
  read too. Only Google News entries (`news:title`) count.
- **Politeness.** Every request goes through `PoliteFetcher`: it names `open-navigator`, checks robots.txt (and
  honours its Crawl-delay) for every sitemap URL on any host, and spaces requests 3 seconds apart per host. A 403 or 429
  stops that host for the rest of the run, with no retry.
- **What it keeps.** An entry whose title says a curated topic keyword as a whole word, the GDELT rule. It lands in
  `bronze.bronze_news_item` with `source = 'news_sitemap'`, `media_type = 'article'`, `outlet_key`, `publisher` (the
  outlet name), `language`, and `published_at` from `news:publication_date`. A time with no zone is read as UTC, and a
  bare date as that day at 00:00 UTC. `raw` holds `sitemap_url`, `news_keywords` and `topic_query_ids`. No article
  text is read.
- **Tests.** `packages/ingestion/tests/test_news_sitemaps.py`, on fixtures in the recorded shape, with no network or
  database.
- **Not yet run against the outlets.** The first `--dry-run` happens on the owner's machine. It is a crawl, so it
  doesn't run from a cloud session.

## Not yet verified

These come from memory, not from a check made for this page. Each is settled by a recorded probe at the start of the
step that depends on it.

- Media Cloud's and Podcast Index's current quotas and terms.
- The exact Creative Commons licence each named outlet uses today.
- Whether GDELT's page timestamp is in UTC. The loader reads it as UTC.
- The legal reading in "The `unstated` tier". The two cases were checked against published summaries on December
  3, 2026; a lawyer has not reviewed it.
- How long CPU transcription takes per hour of audio on this machine.
