---
sidebar_position: 65
title: News and podcasts linked to topics, decisions, bills and officials
description: Design for scanning local news and podcasts legally and for free, and linking each item to a place, topic, meeting decision, state bill and public official (#1667).
---

# News and podcasts linked to topics, decisions, bills and officials

**Status:** proposed on December 3, 2026 ([#1667](https://github.com/getcommunityone/open-navigator/issues/1667)).
Nothing on this page is built yet.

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
- for a podcast, the time in the episode when the publisher gives one.

## Rules every loader obeys

These restate [Privacy and data ethics](./privacy-and-data-ethics.md) for this source.

- **Facts, a quote and a link.** We store the URL, headline, outlet, date, the publisher's own summary, and only
  the whole sentences that matched a tracked term. We never store or serve a full article or a full transcript.
  `raw` keeps named metadata fields only: a feed's full-text fields (`content`, `content:encoded`, a long
  `description`) are dropped before landing.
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

GDELT's bulk files are about 1 GB a day. The loader streams each file, keeps the rows whose title, URL or
organizations match a tracked term, and discards the rest. Nothing unmatched is written to disk.

Outlets that publish under a Creative Commons licence (States Newsroom's state sites, ProPublica, The Conversation)
get a `license` value on their outlet row. The first build treats them like every other outlet.

## Tables

All loaders live in `packages/ingestion/src/ingestion/news/` and run as `python -m ingestion.news.<module>`
(`sitemaps`, `gdelt_gkg`, `podcasts`, `mediacloud`). Matching is dbt only.

### Landed by the loaders

| Table | One row per | Key | Columns |
|---|---|---|---|
| `bronze.bronze_news_item` | source and URL | `news_item_id` (md5 of `source` and `url`, as today) | `source`, `media_type`, `outlet_key`, `url`, `title`, `publisher`, `published_at`, `snippet`, `language`, `audio_url`, `transcript_url`, `raw`, `first_seen_at`, `last_seen_at` |
| `bronze.bronze_news_item_passage` | kept passage | `news_item_passage_id` | `news_item_id`, `passage_index`, `passage`, `start_seconds`, `passage_source` |
| seed `news_outlet.csv` | outlet | `outlet_key` | `outlet_name`, `website_url`, `outlet_type`, `state_code`, `home_jurisdiction_id`, `license`, robots check columns |

`media_type` is `article`, `press_release`, `podcast_episode` or `video`. `passage_source` is `article_page`,
`show_notes` or `publisher_transcript`. `local_news_feeds.csv` gains `outlet_key` and `feed_kind` (`rss`,
`news_sitemap`, `podcast_rss`).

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
- `gdelt_place`: GDELT's geocoded place id equals `jurisdictions.ansicode`.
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
- **Podcasts start from what the publisher gives.** Show notes and published transcripts need no audio download and
  no compute. Transcribing matched episodes ourselves (CPU only) is a later decision for the owner.
- **Bulk files, not the GDELT search API.** The search API answered 429 for hours from two networks (#542). The
  bulk files are plain downloads with no query limit.

## Order of work

Each step is its own issue and pull request.

1. Land: `bronze_news_item`, the `news_outlet` seed, the sitemap loader, and a recorded probe of the GDELT bulk
   files that settles #542.
2. `news_item`, `news_item_passage` with the passage gate and its known answers, and the place, topic and company
   links.
3. The bill, official, meeting and decision links, with the bill rule moved from `meeting_bill_link` into a shared
   macro.
4. `GET /api/news` and the "In the news" block on topic and decision pages, then bill and official pages.
5. Podcasts: Podcast Index discovery, feed reading, publisher transcripts.
6. Later: Media Cloud; lawsuits confirmed in CourtListener; company facts confirmed in SEC EDGAR full-text search
   (its User-Agent needs a contact email, read from `OPEN_NAVIGATOR_CONTACT_EMAIL` in the environment and never
   committed or logged).

Before step 4 adds these marts to the Neon mirror, step 2 measures their size against the Neon budget.

## Not yet verified

These come from memory, not from a check made for this page. Each is settled by a recorded probe at the start of the
step that depends on it.

- That the GDELT bulk files are still published every 15 minutes, their size, and that each row carries the page
  title and a place id that maps to `jurisdictions.ansicode`.
- What share of the outlets in `local_news_feeds.csv` publish a news sitemap that robots.txt lets us read.
- Media Cloud's and Podcast Index's current quotas and terms.
- The exact Creative Commons licence each named outlet uses today.
