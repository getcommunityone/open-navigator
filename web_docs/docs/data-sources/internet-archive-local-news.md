---
title: Internet Archive local news
description: How we find each place's local news from the last four weeks in the Internet Archive's Local News – U.S. collection, read through the Wayback Machine, and how a news site is matched to its place.
sidebar_label: Internet Archive local news
---

# Internet Archive local news

Issue: [#4896](https://github.com/getcommunityone/open-navigator/issues/4896).

The Internet Archive saves a list of US local news websites every day, so their pages survive if the paper
closes. The collection is [Local News – U.S.](https://archive.org/details/local-news-us) (`local-news-us`). We read
which stories each site's homepage listed in the last four weeks and link each story to the place the site serves.

## What we keep

For each story: its headline as the site printed it, the date when the URL carries one, the story's own link and a
link to the Internet Archive's saved copy of the homepage that listed it. We keep no article text. For each site:
what its newest saved homepage says about itself (title, site name, description, and the address in its structured
data). No person's details are read.

## How it works

| Step | Command | Where it runs |
|---|---|---|
| Load the site list (about 6,171 sites, 523 of them Patch town pages) | `python -m ingestion.internet_archive.local_news sites` | Here |
| Read each site's saved homepages | GitHub workflow **Internet Archive local news** (`ia-local-news-wayback.yml`) | GitHub Actions |
| Land the results | `gh run download <run-id> -D data/cache/ia_local_news/<run-id>` then `python -m ingestion.internet_archive.local_news load data/cache/ia_local_news/<run-id>` | Here |
| Match sites to places and stories to places | `python -m hosting.dbt_guard -- build --select stg_ia_local_news__site int_ia_local_news_site__place stg_news_item news_item news_item_jurisdiction` | Here |

The crawl files themselves are access-restricted, so we read the pages through the Wayback Machine. This machine's
VPN blocks `web.archive.org`, so the reading runs on GitHub. Each site gets:

1. One lookup of the days its homepage was saved since 10 days before the window. Asking for a whole site's captures
   scans every capture the site ever had and took about 47 seconds a site, so we don't.
2. Up to three saved homepages spread across the window, and the last one saved before it. A story that was already
   on the homepage before the window is left out, unless its URL dates it inside the window.

Stories come from the homepage's links, with the link text as the headline. Sites that build the page from data in
a script (WordPress VIP, Arc XP) carry a `headline` field next to each story's URL instead. The page's own order
(headline before URL, or after) pairs them, never a guess across stories.

Politeness: every request names `open-navigator`, one shard runs at a time (`max-parallel: 1`), and requests are at least
2.5 seconds apart (24 a minute: the Wayback Machine's CDX API refuses an IP above roughly that, #4943). A 5xx is retried
once. A 429 with a wait of up to 5 minutes is waited out once; three refused or timed-out connections in a row wait
10 minutes once. A second 429, a second run of three refused connections, or a 403 stops the shard and keeps what it
has read. Patch town pages go first, because their address names the town. The run uses 16 shards of about 386 sites
each so every shard stays under the 350-minute job limit; at about 30 to 50 seconds a site, all 6,171 sites take about
two to three days. For a quick batch of specific cities, pass the optional `sites` input (comma-separated `site_key`
values) when dispatching the workflow; it runs only shard 0 for those sites (#4958).

## How a site is matched to its place (`int_ia_local_news_site__place`)

The first rule that names exactly one city or town wins:

| Rule | Example |
|---|---|
| `patch_path`: a Patch town page's state and town, with spaces and hyphens ignored and a trailing state code dropped | `patch.com/california/beverlyhills` → Beverly Hills, CA |
| `jsonld_address`: the `addressLocality` and `addressRegion` in the homepage's structured data | `tuscaloosanews.com` → Tuscaloosa, AL |
| `title_city_state`: "City, ST" or "City, State" in the homepage title, then site name, then description | "Example Gazette \| Springfield, MO" |
| `metro_paper`: a curated row in `ia_local_news_metro_paper_place` (#4965), used only when the three rules above find no place | `ajc.com` → Atlanta, GA; `seattletimes.com` → Seattle, WA |

An exact name match beats one with "city", "town", "village", "township" or "borough" removed (Patch's Cheshire is the
town of Cheshire, not Cheshire Village). After that a city beats a town. A site that still fits two places gets
none. Patch neighbourhood pages (Hollywood, La Jolla) match no government, so they get no place.

Big metro papers often name their city without a `"City, ST"` homepage string or a JSON-LD address, so the first
three rules leave them unmatched and their stories never reach `place_local_news`. The `metro_paper` seed is the
source-backed table for those outlets: each row names one `site_key`, one city or town `jurisdiction_id`, the paper's
own homepage as `source_url`, and the homepage wording as `evidence`. A paper whose homepage names several cities
(for example Rough Draft Atlanta) is left off, so each seed row names one place from the paper's own homepage.
Competitor hosts stay excluded (#4962). When an earlier homepage rule already names exactly one place, that rule
wins and the seed is unused.

A story from a matched site reaches `news_item_jurisdiction` with `match_basis = 'outlet_home'`.

## Where it shows (#4916)

A place's **Local News** tab (`/jurisdiction/:id/news`) shows the local government stories from the place's own news
sites from the last four weeks, next to the topic stories it already had. They come from `place_local_news` (served
in `public`; local only until the owner publishes it), through `GET /api/news?jurisdiction_id=…` with no topic. Each
story links to the newsroom's page and to the Internet Archive's saved copy of the homepage that listed it.

A story is shown when all of these hold:

1. Its site serves one city or town (the matching rules above).
2. Its headline names a local government body, action or public service, as whole words: a council, board, mayor or
   vote; a budget, tax, zoning or ordinance; or a public service such as parks, transit, sidewalks, the library or
   the animal shelter. The word is kept as `match_text` and marked in the headline. Crime, sports, weather and
   shopping headlines don't name one, so they stay off. Sports, obituary and opinion pages are left out by their
   address.
3. It passes the same name gate as every other news story: `news_gate` in dbt, and again in the API when it is
   served. A headline with a first name, an initial or a withheld word is left out, never shortened.

Patch's newsletter copies ("🌱 Patch AM: …") lose that prefix, so they collapse into the story itself.



- The list covers the sites the Internet Archive chose to save, not every local outlet.
- A site that blocks the Internet Archive, or whose homepage is drawn only in the browser, gives no stories.
- A headline is only as recent as the newest saved homepage, usually a day or two old.
- National and regional sections of a big paper (sports, opinion) are listed too, with no topic filter at this step.

## Competitor exclusion (#4962)

`archive.org` is our primary source for local news. Proprietary competitors — including **Patch** (`patch.com`), whose
terms forbid scraping and AI training — are excluded from the seed list (`EXCLUDED_COMPETITOR_HOSTS`), place matching
(`int_ia_local_news_site__place`), and served stories (`place_local_news`). Only `openpublica.com` is exempted from the
competitor exclusion.

## Source and terms

The Internet Archive's Wayback Machine (`https://web.archive.org/`), CDX API
(`https://web.archive.org/cdx/search/cdx`). We keep headlines and links only and link back to both the story and the
saved copy. See [Citations](./citations.md).
