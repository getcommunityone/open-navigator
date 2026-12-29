---
sidebar_position: 68
title: News refresh from a Google News paste
description: How a person searches Google News, pastes the results on /admin/news-refresh, and how we parse them, match places by code rules and save the stories into news_story.
---

# News refresh from a Google News paste

[#3199](https://github.com/getcommunityone/open-navigator/issues/3199). Our news feed (GDELT, see
[News and podcast linking](./news-podcast-linking-design.md)) misses a lot of local coverage. On 2026-12-11
`public.news_story` held no Alabama data center story while a Google News search for "data centers alabama" showed ten
current ones. The news refresh screen lets a person add them by hand.

**We never query Google.** The page shows a link; the person opens it in their own browser, copies the results page
and pastes it back. Our server only reads the pasted text (the same rule as the
[Google website lookup](../data-sources/google-website-lookup.md)).

## The flow

1. Open `/admin/news-refresh` (Admin, "News refresh" tab; admins only, like the website lookup). `?topic=&state=` picks
   the topic and state on load, for example `/admin/news-refresh?topic=data-centers&state=AL`.
2. Pick one of the 8 active topics (`topic_activation.csv`) and a state. The search words default to the topic's name
   and the state's name ("data centers alabama"); edit them if you like. Click **Open Google News**.
3. On the Google News results page, select all, copy, and paste into the box. Click **Preview**.
4. The preview lists one row per story: publisher, headline and snippet, published date, and the place matched, with
   the words that matched. Untick any story that isn't about the topic. Stories already saved are marked and unticked.
5. Click **Save**. The stories show on the site after the next dbt build of `news_story`.

## Parsing the paste

`ingestion.news.paste.parse_paste` (package `ingestion`). A Google News results page pastes as one block per story:

```
AL.com                                   publisher
'Far from the finish line': ...          headline
Breland Companies wants to ...           snippet (one or more lines)
.                                        a lone dot (dropped)
1 hour ago                               age
```

- A story ends at its age line. A relative age ("1 hour ago", "4 days ago", "3 weeks ago", "yesterday") is counted
  back from the time of the paste and stored with `story_at_precision = 'about'`. A printed date ("Dec 3, 2025",
  "3 Dec 2025", "2025-12-03", "12/3/2025") is that day, precision `day`.
- The search box line and Google's tabs (AI Mode, All, Images, News, Maps, Forums, Videos, More, Tools and similar) are
  skipped, and so is any line that isn't part of a story. The preview lists every skipped line; nothing is guessed.
- **A cut-off last story is kept with no date.** A paste often ends part way through the last story (the owner's
  paste ends inside the Tuscaloosa Thread snippet, with no age line). If it has a publisher and a headline it is kept,
  `story_at` is null, and the preview says "No date in the paste". A block in the middle with no age line is skipped.

The owner's paste of 2026-12-11 is the test fixture
(`packages/ingestion/tests/fixtures/news/google_news_paste_data_centers_al_2026_12_11.txt`, 10 stories).

## Matching places (code rules, no AI)

`ingestion.news.paste.match_place`, against the state's government counties, cities and towns in
`public.jurisdictions` (`is_government` and `jurisdiction_type` in county, city, town). `is_government` matters: in
Alabama the rows typed `town` are census county divisions, not governments, while in New England a town is the
government. City and town types vary by state, so the match is on the name and the type is only carried along.

- A name matches as a whole word, case-sensitive ("Union" the city, not "union" the workers). A county matches by its
  full name ("Lowndes County"), never the bare word.
- The headline is read first, then the snippet. The first place named wins.
- A dateline at the start of a snippet ("HUNTSVILLE, Ala. —") is where the reporter filed from, so it is not read.
- A name followed by a word that makes it an institution or a team ("Tuskegee Airmen", "Auburn University", "Auburn
  football") is not the place.
- A name two places of the state share is never matched: the story stays state-level.
- No place found: the story is state-level (`jurisdiction_id` null, `state_code` set), and shows on the state's pages.

## Storage

| Layer | Relation | Grain and keys |
|---|---|---|
| bronze | `bronze.bronze_news_paste` | One row per paste, kept whole: `paste_id` (PK), `pasted_at`, `pasted_by` (the admin's user id, not an email), `topic_slug`, `state_code`, `query`, `raw_text`. |
| bronze | `bronze.bronze_news_paste_story` | One row per saved story: `paste_story_id` (PK, md5 of topic, publisher and headline, normalised), `paste_id` (FK), headline, snippet, age line, `story_at`, `story_at_precision`, `jurisdiction_id`, the matched words, `url`, `url_kind`. |
| staging | `stg_news_paste_story` | One row per `paste_story_id`, typed, with the de-duplication keys. |
| marts | `news_story` (served as `public.news_story`) | One row per story and topic. PK `news_story_id`; FKs `news_item_id` → `news_item` (null for a pasted story), `jurisdiction_id` → `jurisdictions`; `paste_story_id` is checked against `stg_news_paste_story` by a relationships test (a view can't be a Postgres FK target). |

The admin API creates the bronze tables on first use (`ingestion.news.paste_store`), and the dbt on-run-start macro
`ensure_news_paste_tables` creates the same empty tables so the models build in a fresh warehouse.

`news_story` unions the feed rows with the pasted rows and adds:

- `source`: `paste`, or the feed's name for feed rows (`gdelt_gkg` today).
- `url_kind`: `article` (the publisher's page) or `search`.
- `story_at_precision`: `exact`, `day` or `about`.
- `paste_story_id`: the pasted row, null for feed rows.

It de-duplicates on topic, publisher and normalised headline (lowercase letters and digits). A feed row wins over a
pasted one, because it holds the publisher's own link. Pasted rows skip the feed's Jev screen and topic-word test (a
person chose them for the topic, so `match_text` may be null), but pass `news_gate` like every row, and `GET /api/news`
runs the private-name gate again when it serves them.

## Websites we never show as news

The seed `dbt_project/seeds/news_excluded_source.csv` lists websites whose stories are never served, whoever found them: a
feed, or a person who pasted a results page (#5603). Two kinds:

- `hate`: a hate site, such as a white-nationalist or neo-Nazi publisher (`AGENTS.md`, "Content safety").
- `advocacy`: the outlet of a group that argues for one side of a question we cover, such as firearms or water fluoridation.
  Both sides are listed alike (`AGENTS.md`, "Nonprofit and neutral"), and `note` names the side.

A newspaper, station or independent newsroom is never listed for its opinions or its funding. The rule is about who publishes
the story, not what the story says.

A story is left out when its link is on the listed host or a subdomain of it, or when its publisher is the host or the listed
name (a pasted story links to a search, so only the publisher's name can match). `news_story` leaves it out when it is rebuilt,
and the API checks again when it serves `/api/news`, `/api/news/{id}`, News search and a place's public safety news. Nothing is
deleted from bronze.

**To add a website:** add a row to the seed and the same host and name to `EXCLUDED_SOURCES` in
`packages/core-lib/src/core_lib/privacy/news_gate.py` (a test fails when they differ). Then run
`dbt seed --select news_excluded_source` and `dbt run --select news_story`.

## The link is a search, never the article

We don't hold a pasted story's article URL. Its `url` is a Google search for the exact headline, with
`url_kind = 'search'`. The "In the news" block shows the headline as plain text and a separate "Search for this story"
link, and search results add "link searches for the headline". A later step may find the real article URL on the
publisher's own site, under the AGENTS.md scraping rules.

## API (admin only)

- `GET /api/admin/news-paste/topics`: the active topics, `{topics: [{slug, name}]}`.
- `POST /api/admin/news-paste/preview`: `{topic_slug, state_code, query, text}` →
  `{topic_slug, state_code, query, search_url, stories: [...], skipped_lines}`. Each story has `publisher, title,
  snippet, age_text, story_at, story_at_precision, jurisdiction_id, jurisdiction_name, place_match, place_field,
  match_text, url, url_kind, duplicate, notes`. Saves nothing.
- `POST /api/admin/news-paste/save`: the same body plus `stories: [{title, publisher}]` →
  `{paste_id, saved, duplicates, not_in_paste}`. The server parses the text again and saves only the selected stories
  it finds there, with its own dates and places.

Opinion tagging of news stays in [#3196](https://github.com/getcommunityone/open-navigator/issues/3196).
