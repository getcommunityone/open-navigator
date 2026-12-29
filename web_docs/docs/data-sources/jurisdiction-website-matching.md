---
title: Jurisdiction website matching
description: How official website URLs attach to cities, towns, counties and school districts, and how coverage is counted.
---

# Jurisdiction website matching

`intermediate.int_jurisdiction_websites` collects candidate official websites from these sources:

- GSA `.gov` domains;
- the US Conference of Mayors;
- state municipal leagues;
- the NCES school directory;
- NACo;
- Wikidata;
- each state's own local-government directory, reached from USA.gov (`state_directory`, #2585);
- the English Wikipedia infobox (`wikipedia`, #2758);
- the owner's Google lookup, only answers reviewed official (`owner_lookup`, #2770; see [Google website lookup](./google-website-lookup.md)), ranked after every source but the Census list;
- the Census 2022 Government Units list (`census_cog`, #2872; see [Census list of every US government](./census-government-units.md)), ranked last, so it only fills gaps;
- the curated override seed.

It attaches each URL to one row of `int_jurisdictions`. The `jurisdictions` mart then serves the best URL per jurisdiction as `website_url`.

## Cities and towns share one pool (#2577)

The Census counts two kinds of local place with the same name:

- **places** (`jurisdiction_type = municipality`, served as `city`), and
- **county subdivisions** (`township`, served as `town`).

In New England, New York, New Jersey and Pennsylvania the town (a county subdivision) is the government. Its village center is often a census-designated place (CDP) of the same name, which has no government. GSA also labels New England towns "City".

Until December 2026, every source matched only into the city pool. Lexington, MA's `lexingtonma.gov` landed on the Lexington CDP, and no town had any URL.

Since #2577 the model works like this:

- **GSA name and host matches** search cities and towns together. They rank:
  1. exact name matches;
  2. then a real government (Census `funcstat` A, B or C) over a statistical place;
  3. then the type the GSA label names;
  4. then land area.
- **League directories** may match towns as well as cities, and prefer a real government.
- **The final remap:** a URL that still sits on a CDP (`funcstat` S) moves to the single active town of the same name within about 20 km (0.2° latitude, 0.25° longitude). This covers Wikidata and GEOID matches.

The CDP-to-town remap is skipped when more than one active town matches the name nearby.

## The GSA city field is a mailing address (#3452)

A `.gov` registry row's city is where the registrant receives mail, not the government the domain belongs to. `lakevillagear.gov` is filed in North Little Rock because the vendor's office is there. The same path gave Des Moines the Des Moines Water Works domain (`ciww.gov`) and gave Traverse City, Ashland, Downingtown, Coleman, Delevan and Silver Creek a neighbour's site.

A GSA row is attached to a place when the organization or the agency **is** that government (the names match, or the place name is the longer one). A governing-body role after the place name still counts: "Jefferson County Commission" is Jefferson County, so `jeffcowv.gov` stays even though the domain is an abbreviation. A mailing-city match, and a longer name that is a different body ("Des Moines Water Works"), is kept only when the domain itself contains a word of the place's name (at least four letters).

## A neighbour's site on one place's row (#3656)

Some sources store a neighbour's website on a place's own row. The New York Conference of Mayors directory row for the
Village of Delevan, NY (`delevan_3620115`) gives `https://www.yorkshireny.org`, and Wikipedia's infobox for Delevan
gives `https://www.yorkshireny.gov/`. Both are the Town of Yorkshire's site, so they are right for Yorkshire and wrong
for Delevan.

The domain denylist (`jurisdiction_website_domain_denylist`) can't fix this: it drops a hostname for every place. The
pair denylist seed `jurisdiction_website_pair_denylist` lists one row per (jurisdiction, hostname) that is wrong for that
place only, with the reason. `int_jurisdiction_websites` drops those rows from every source (league, Wikipedia, GSA,
GEOID and the rest), matched on the domain or the host of the URL, so they can't come back on a rebuild. List the bare
and `www.` hosts as separate rows.

Delevan has no other website candidate, so it is served no website until a reviewed source gives the village's own
site (add it to `jurisdiction_website_url_overrides`). After editing the seed, run
`dbt seed --select jurisdiction_website_pair_denylist` and rebuild `int_jurisdiction_websites+`.

### A `.gov` name is not enough

Never add a harvested `.gov` address to the override list on the town's name alone. Many towns share a name inside one state
(four in Wisconsin are called Liberty). Read the site's own front page, and add it only when the page names the place and, where
the name is shared, the right county. On 29 December 2026, of 42 places with no website that a harvest had an address for, 20
passed that check (#5575).

## Counting coverage

`jurisdictions.is_government` is true when the Census `funcstat` is A (active), B or C (consolidated). Census-designated places and statistical county subdivisions have no government and no website. They are not counted as missing a website.

For **school districts** (#3073), `int_jurisdictions` combines the Census unified school-district gazetteer (10,893 rows) with the remaining regular public school districts (elementary-only, secondary-only and regional districts, 2,735 rows) from `bronze_jurisdictions_school_districts_nces_directory`, giving 13,628 school districts with 7-digit NCES GEOIDs. `jurisdictions.is_government` classifies them against the Census of Governments 2022 (`stg_census__government_unit`):

- **Independent school districts** (`sheet = 'school_district'`, elected board and taxing power): `is_government = true` (12,206 districts, up from 0; all 30 all-independent states plus name-matched and state-majority independent districts in the 16 mixed states).
- **Dependent school systems** (`sheet = 'dependent_school_district'`, run by a county, city, township or state — all districts in AK, DC, HI, MD and NC plus dependent systems in mixed states) and fictitious TIGER areas (`funcstat = 'F'`): `is_government = false` (1,422 rows).
- Post-secondary community college districts (371), special/vocational districts (161) and non-operating districts (64) in the Census independent list are not K-12 regular school districts in NCES and stay out of `jurisdictions` (tracked separately as special/post-secondary districts).

Measured on 8 December 2026, in a dry run against the local warehouse:

| State | Active towns | With a URL before | After |
|---|---|---|---|
| MA | 293 | 0 | 208 |
| CT | 149 | 0 | 97 |
| NH | 221 | 0 | 128 |
| ME | 459 | 0 | 72 |
| VT | 237 | 0 | 54 |
| RI | 31 | 0 | 24 |
| NY | 928 | 0 | 201 |
| NJ | 241 | 0 | 48 |
| PA | 1,546 | 0 | 24 |
| All states | 16,157 | 0 | 982 |

The towns still missing a URL in New England are mostly not in GSA's `.gov` list: they use `.ma.us`, `.org` or `.com` hosts. Those come from the state directory crawl (#2538, #2555) and the URL checker (#2537).

## State directories (#2585)

USA.gov's [local governments](https://www.usa.gov/local-governments) page points to each state's own list of its
counties, cities and towns (for Massachusetts, [mass.gov's city and town websites](https://www.mass.gov/lists/massachusetts-city-and-town-websites)).
The crawler (`python -m scrapers.state_directories.crawl`) reads those lists and `python -m ingestion.state_directories.links`
loads their off-site links into `bronze.bronze_state_directory_link`. `int_state_directory_jurisdiction_url` keeps a link
when its text names exactly one county, city or town in that state, and `int_jurisdiction_websites` serves it as
`website_source = 'state_directory'`. It ranks after the state municipal league and before the US Conference of Mayors.

- The crawler identifies with the shared honest User-Agent (#2701). mass.gov refused the older string that had no
  contact, and reads the full list of 351 cities and towns with the new one.
- Illinois, Michigan, New Hampshire, South Dakota, Tennessee and Mississippi still answer 403 over the VPN and from the
  home line, so the crawler stops there (AGENTS.md, "Scraping").

Measured on 8 December 2026 against the local warehouse, after this change and #2587:

| Kind (real governments only) | Count | With a URL | Share |
|---|---|---|---|
| Cities | 19,467 | 11,950 | 61.4% |
| Towns | 16,203 | 1,128 | 7.0% |
| Counties | 3,145 | 3,071 | 97.6% |

Counted over every row, including census places with no government, cities moved from 12,759 to 12,507 URLs: about
250 URLs moved from a same-name census place to its town (Abington and Lexington, MA). Towns moved from 0 to 1,131.

| State | Active towns | With a URL |
|---|---|---|
| MA | 293 | 291 |
| CT | 169 | 98 |
| NH | 221 | 128 |
| ME | 459 | 93 |
| VT | 237 | 54 |
| RI | 31 | 24 |
| NY | 933 | 201 |
| NJ | 241 | 85 |
| PA | 1,546 | 24 |

### Pages the owner saved (#2555)

When a state host refuses us, the owner can open its public page in their own browser and save it. We never get
past a refusal with a browser identity or a headless browser.

- `python -m scrapers.state_directories.import_saved --state ST --url <original address> --file <saved.html>` files
  a saved page in the crawl cache, so `python -m ingestion.state_directories.links` loads it like a crawled page. It
  refuses a saved bot-check page.
- `python -m scrapers.state_directories.nh_officials_pdf --file <pdf>` reads New Hampshire's "Municipal Officials"
  PDF (https://mm.nh.gov/files/uploads/dot/remote-docs/nh-officials-directory.pdf). It pairs each town with the website
  link at the same height and reads no officials' names or emails.
- `python -m scrapers.state_directories.ne_cities_pdf --file <pdf>` reads the Nebraska Secretary of State's
  "Cities and Villages" PDF (2019).
- Saved copies are kept under `data/cache/state_directories/<ST>/saved/`.
- The matcher drops "Township" and "Charter Township" from link text ("Baldwin Township") and matches it to the
  town (#2750).

Loaded 9 December 2026: Michigan and South Dakota county pages, New Hampshire (226 towns), Nebraska (266 cities and
villages), and Minnesota's city, county and township pages. Real governments with a URL, before → after:

| State | Kind | Before | After |
|---|---|---|---|
| NH | towns | 128 of 221 | 211 of 221 |
| MN | towns | 13 of 1,776 | 75 of 1,776 |
| NJ | towns | 85 of 241 | 187 of 241 |
| NE | cities | — | 398 of 528 |

Nationally: cities 12,137 of 19,467 (62.3%), towns 1,735 of 16,203 (10.7%), counties 3,072 of 3,145 (97.7%).
Tennessee's MTAS list (https://www.mtas.tennessee.edu/cities_websites) answers 404 to us and Connecticut's portal
doesn't connect; both wait for a saved copy. Mississippi publishes no list of municipal websites.

### Wikidata (#2728)

`python -m ingestion.wikidata.download --all-us-states --types county,city --force` then
`python -m ingestion.wikidata.enrichment` refill `bronze.bronze_jurisdiction_wikidata_enrichment`, and
`int_wikidata__jurisdictions_enriched` matches each item to a Census place or county.

- The city query requires a FIPS 55-1 place code (`P774`) and the county query a FIPS 6-4 county code (`P882`).
  Before #2728 the city query returned every item in a state (hotels, churches) and the county query returned nothing.
- Wikidata gives the full 7-digit state+place code (Compton `0615044`). The join compares it whole; padding it to five
  characters truncated it and matched the wrong place.
- When two items fit one place (Skagway, Red Rock), one is kept: the label that matches the Census name, then one
  with a website, then the oldest item.
- `int_jurisdiction_websites` still carries forward its last Wikidata rows if the enriched model is missing.

Loaded 9 December 2026: 52,534 place items (12,847 with a website) and 3,777 county items (3,102). The website model
now has 13,365 Wikidata rows, against 12,620 carried forward before. Real governments with a URL: cities 12,028 of
19,467 (61.8%), towns 1,127 of 16,203 (7.0%), counties 3,072 of 3,145 (97.7%).

## Website matching quality page (#2759)

The admin page `/admin/jurisdiction-quality` ("Data quality") reports how many
jurisdictions have a primary website and which source supplied it. Its denominator is **real governments only**.

- `gold.jurisdiction_mapping_analysis` (one row per jurisdiction) carries `is_government`: Census `funcstat` A, B or C for
  counties, cities and towns, `E` for school districts, and every state. Census-designated places are false and are left
  out of every total on the page and in `dq_jurisdiction_mapping_summary*`.
- Towns and townships (`jurisdiction_type = township`) are in the mart and form the **Towns & Townships** tile, together
  with villages and boroughs. `GET /api/jurisdiction-mapping/unmapped?entity=township` lists townships alone.
- `has_state_directory_source` flags the state-directory source, and the page's "Primary URL by source" card credits it as
  "State directory".
- **Admins only since 16 Dec 2026 ([#4146](https://github.com/getcommunityone/open-navigator/issues/4146)).** It was a
  public Data Explorer tab. The old address redirects. Every `/api/jurisdiction-mapping/*` route answers 401 to an
  anonymous request and 403 to a signed-in non-admin, and none is in the shared response cache.
- The page reads `GET /api/jurisdiction-mapping/quality-snapshot`, which serves `data/admin/jurisdiction_mapping_quality.json`
  (404 when the server holds none, as production does: deploys don't ship it). Never write it under `web_app/public`,
  which anyone can download. The API, the Vite dev server and nginx answer 404 for that file name on every path, and the
  deploy scripts leave it out.
- The file is written by `python -m ingestion.jurisdictions.mapping.export_quality_json` (it reads the `dq_*` marts from `gold` when `public`
  does not serve them). The nightly crawl (`.claude/commands/nightly-crawl.md`, step 4) rebuilds
  `int_jurisdiction_websites`, the mart and the `dq_*` rollups, then re-runs the export, so the page no longer goes weeks
  stale.

Measured 2026-12-09 on the local warehouse, real governments with a primary website. The first column is from the
#2759 change; the second is after the Wikipedia, league-directory and Texas sources (#2758, #2757, #2789, #2824) and
the export refresh (#2844):

| Type | Governments | #2759 | 9 Dec, evening |
|---|---|---|---|
| County | 3,145 | 3,072 | 3,098 (98.5%) |
| Municipality (cities, villages, boroughs) | 19,467 | 12,137 | 15,400 (79.1%) |
| Township (towns and townships) | 16,203 | 1,735 | 6,628 (40.9%) |
| School district | 10,872 | 9,946 | 9,946 (91.5%) |
| State | 52 | 52 | 52 |

The "Primary URL by source" card counts `wikipedia` and `owner_lookup` since #2844 (`primary_from_wikipedia`,
`primary_from_owner_lookup` in the `dq_jurisdiction_mapping_summary*` rollups). On 9 December Wikipedia was the primary
source for 2,861 municipalities and 4,079 townships. The page's JSON is gitignored and local: it is current only after
the export runs.

**Special districts and the Census list (#2919).** The page also shows:

- **A Special districts row** under the tiles, read from `public.special_districts` (#2872). It shows the number of
  districts, how many have a website and how many are tracked. Districts aren't jurisdictions yet (#2880), so they have
  no tab and aren't in the totals above. The export writes them as `special_district` (`entity`, `total`,
  `with_website`, `tracked`), or `null` when the relation isn't published, and the page then shows no row.
- **A "Census list" source.** `census_cog` (the Census 2022 Government Units list) fills gaps for counties, cities and
  towns, and the `jurisdiction_mapping_primary_from_source_columns` macro counts it as `primary_from_census_cog`. In a
  summary mart built before that column existed, the export writes `null` (unknown), not 0, until dbt rebuilds the
  `dq_jurisdiction_mapping_summary*` models.

Before this change the page counted every census place: municipalities read 12,709 of 32,333 and townships were absent.

## Fetching Wikidata (#2701)

The Wikidata download (`python -m ingestion.wikidata.download`) and the older scraper client send one honest
User-Agent: `open-navigator/1.0 (https://github.com/getcommunityone/open-navigator; <contact>)`, with the contact taken
from `OPEN_NAVIGATOR_CONTACT_EMAIL`. This follows the Wikimedia User-Agent policy and AGENTS.md, "Scraping".

- `WIKIDATA_USER_AGENT` is optional. A value that doesn't contain `open-navigator` (a browser string, for example) is
  ignored with a warning and the default is used.
- `WIKIDATA_USER_AGENT_POOL` is no longer read: nothing rotates user agents.
- Keep the request rate low (`WIKIDATA_THROTTLE_RATE_PER_SEC=1.0`). A 429 means slow down, not change identity.

## Discovery fetches (#3375)

The website discovery helpers in `scrapers.discovery` (mayor and council pages, county commission and municipalities
pages, the YouTube link search, social media discovery, the URL discovery agent, and `http_fetch.fetch_page_html` with
its Playwright fallback) send the same honest User-Agent, `scrapers.discovery.http_fetch.USER_AGENT`, which is the
shared `core_lib.http.USER_AGENT` since #3561 (below). They used to send a Chrome browser string
(`BROWSER_USER_AGENT`, now removed).

- A session the caller passes in has its `User-Agent` set to `USER_AGENT`, so a browser string set by the caller is
  not sent either.
- The legacy `scripts/datasources/jurisdiction_pilot/` runners import `USER_AGENT` instead.
- `packages/scrapers/tests/test_discovery_user_agent_3375.py` fails if any of these requests, or any line in
  `scrapers/discovery/`, carries `Mozilla/` without `open-navigator`.
- The YouTube caption and audio tools and city archive audio downloads use the shared identity (#3795).
  The yt-dlp calls set it in `http_headers`. A site-specific client can supply its own headers.
  Check transcript, metadata and archive audio access on the owner's machine with the VPN guard in place.

## One User-Agent (#3561)

Every fetcher in `packages/scrapers`, `packages/ingestion` and `packages/core-lib` sends one User-Agent,
`core_lib.http.USER_AGENT`:

```text
open-navigator/1.0 (communityone.com/about)
```

- It names us (`open-navigator` is also the robots.txt product token) and points a site owner at the About page, which
  says how to reach us. It holds no scheme, no `+` and no email address.
- Why so short: vendor and government firewalls refuse a User-Agent that holds a web address. Checked 14 Dec 2026,
  Legistar's API answered `open-navigator/1.0 (+https://github.com/getcommunityone/open-navigator; public meeting index)`
  (the website survey's old string) with 403 and this one with 200. The discovery audit counted 4,365 sites that
  blocked the survey under the old string. `scrapers.platforms.http` records the same rule (#3236, #3237).
- `core_lib.http.BaseAsyncClient` sends it unless the source sets its own `User-Agent`, so no client falls back to
  `python-httpx/…`.
- Retired identities, among them `OralHealthPolicyBot` (YouTube Discover), `CommunityOne-Civic-Ingestion-Bot`,
  `Mozilla/5.0 (FEC Bulk Downloader/1.0)`, the Chrome strings in Ballotpedia and the homepage PDF browser, and about
  forty per-module variants of `open-navigator (…)`.
- `packages/scrapers/tests/test_one_user_agent_3561.py` fails if a source file in those packages hard-codes a browser
  string or a User-Agent that doesn't name open-navigator, outside the exceptions below.

Exceptions, each with its reason:

| Where | What it sends | Why |
|---|---|---|
| `scrapers.platforms.http` (meeting platform reader) | `OpenNavigatorMeetingReader/1.0 (open-navigator)` | Tested against every vendor (#3236); its robots.txt product token is `OpenNavigatorMeetingReader` |
| Wikidata (`ingestion.wikidata.download`, `scrapers.wikidata.wikidata_integration`) | `core_lib.http.honest_user_agent("WIKIDATA_USER_AGENT")` | Wikimedia's policy asks for a contact; the value is configurable but must name open-navigator (#2701) |
| `ingestion.data_centers.site_address` | the contact email from `OPEN_NAVIGATOR_CONTACT_EMAIL` | The service asks automated clients for an email |
| `ingestion.manual_recording.facebook` | `OpenNavigatorMeetingSaver/1.0 (open-navigator; …)` | The person-run one-video tool the owner reviewed (#3465) |

No file in `scripts/` or `api/` may send a browser string or a retired name either (#5064, 2026-12-21). A few there still
send their own honest name, such as `OpenNavigatorChampDS/1.0`, instead of the shared one. Until then the county crawl, the
CivicClerk sync, the sitemap reader, the CHAMP download, the curated sources and the API's document proxy sent a browser
string or the retired name.

## Wikipedia infoboxes (#2758)

Many townships' and small towns' sites are named only in their Wikipedia article's infobox (`| website = ...`), not
in Wikidata's P856. `python -m ingestion.wikipedia.infobox_websites` reads them:

1. Each active city, town, township and county's GNIS id (`int_jurisdictions.ansicode`) goes to the Wikidata query
   service (P590), which returns its English Wikipedia article. The match is exact; no names are compared.
2. The Wikipedia API returns the articles' wikitext, 50 at a time, and the infobox `website` value is parsed
   (`{{URL|...}}`, `[http://... label]`, a bare URL or domain). `{{Official URL}}` with no argument reads Wikidata,
   which these places lack, so it gives nothing.
3. Rows go to `bronze.bronze_wikipedia_jurisdiction_website` (PK `gnis_id, article_title`); an article with no
   website is stored with `website_url` null. The run goes one state at a time and skips places already read
   (`--refresh` re-reads them). It is polite to Wikimedia: `open-navigator` with a contact, one request at a time at
   least 1 second apart, `maxlag=5`, back-off on 429, 5xx and dropped connections.

`int_jurisdiction_websites` adds them as `website_source = 'wikipedia'`, ranked last, and drops: social and archive
links (Facebook, web.archive.org); a URL Wikipedia gives to three or more places (a county or portal page copied
onto each township); and a town's or township's URL that is its county's own infobox URL. Source: Wikipedia,
CC BY-SA 4.0.

Read 9 December 2026: 38,388 articles, 23,772 with a website; 23,619 rows after the checks. Active governments with
a website, before and after (with the Minnesota league directory, #2757):

| Class | Places | Before | After |
|---|---:|---:|---:|
| Township | 14,062 | 358 (2.5%) | 3,370 (24.0%) |
| City | 10,213 | 7,480 (73.2%) | 8,731 (85.5%) |
| Town | 7,863 | 3,631 (46.2%) | 5,965 (75.9%) |
| Village | 3,709 | 1,887 (50.9%) | 2,665 (71.9%) |
| County | 3,063 | 2,993 (97.7%) | 3,014 (98.4%) |
| Borough | 1,233 | 683 (55.4%) | 1,013 (82.2%) |
| Charter township | 118 | 5 (4.2%) | 116 (98.3%) |

Townships still missing most: Iowa (0 of 1,598), North Dakota (3 of 1,306), Kansas (8 of 1,232), South Dakota (1 of
899), Minnesota (353 of 1,776), Illinois (197 of 1,426). Their Wikipedia articles mostly have no website.

## Minnesota league directory (#2757)

The May 2026 Minnesota league cache held League resource pages, not cities. `python -m scrapers.leagueofcities.lmc_mn`
now reads the League of Minnesota Cities' public city directory (https://www.lmc.org/news-publications/publications/city-directory/):
one search for all cities on `mylmc.lmc.org/cms/cities/citydirectory.aspx`, then each city's detail page, at least 2 seconds
apart, as `open-navigator`. It reads the website, county, population and the city office's official contact (phone, fax, email, mailing
address, office hours, council meeting time; #2774) by the page's field ids and writes
`data/cache/leagueofcities/MN/cities.json` (the old file is kept as `cities.2026-05-14.json`); detail pages are cached in
`MN/lmc_detail/`, so a re-run fetches only the search. `python -m ingestion.leagueofcities.directories --states MN` loads it
(set `DATABASE_URL` to the warehouse: the loader does not read `.env`, prefers the Neon variables, and otherwise falls back to
SQLite).

Read 9 December 2026: 857 cities, 668 with a website, 852 with an office phone, 809 with an office email and 857 with a
mailing address. The pages name no person. Phone, email and address land in `bronze.bronze_jurisdictions_municipalities_league`;
no served model reads them yet. Minnesota cities with a website went from 563 to 691 of 855 (with the Wikipedia source,
#2758).

## Wisconsin towns and New York cities and villages (#2789)

Two associations publish public member lists with websites:

- **Wisconsin Towns Association** (https://www.wisctowns.com/resources/town-websites/): one table of 886 towns, county
  and website. `python -m ingestion.leagueofcities.wisctowns` reads it in one request.
- **NY Conference of Mayors** (https://www.nycom.org/about/city-village-directory): 577 cities and villages; each detail
  page gives the website and the office's mailing address, phone and fax (the pages name no person).
  `python -m ingestion.leagueofcities.nycom` reads them 2 seconds apart and caches them in `NY/nycom_detail/`.

Both write league `cities.json` files with each row's Census GEOID, resolved exactly: a Wisconsin town by name and
county (the county's 5-digit GEOID starts the town's 10-digit one, because Adams, Wilson and other names repeat across
counties); a New York city or village by name and type (lsad 25 or 47). Names compare without spaces or punctuation,
with Mount and Saint as Mt and St. A name that fits two places, or none, keeps no GEOID. `ingestion.leagueofcities.directories`
keeps a GEOID the file gives (`jurisdiction_match_method = 'source_geoid'`) and `census_geoid` now holds 10 characters.
The Wisconsin list gives a few towns their county's home page (`co.pierce.wi.us`); those URLs are dropped unless the
path names the town (`dunncountywi.gov/townofgrant`).

Read 9 December 2026: Wisconsin 886 rows, 875 with a website after that check, 883 with a GEOID; New York 577 rows, 574
with a website, 576 with a GEOID (the Village of Ateres, incorporated after the Census list, has none). Active
governments with a website: Wisconsin towns 833 to 969 of 1,243, New York villages 519 to 523 of 533 (New York cities
were already 62 of 62). Three Wisconsin villages (377 to 374) lost a URL that belongs to the town of the same name.

## Texas league city websites (#2824)

`bronze.bronze_tml_city` (the Texas Municipal League directory, #2520, loaded in full under #2809) gives 997 Texas city
websites. `int_jurisdiction_websites` adds them as `website_source = 'league'` (`website_record_key = 'tml|' ||
tml_city_id`), matched to the one active Texas Census place whose name equals the TML name without its "City/Town/
Village of" prefix, comparing letters and digits only. On 9 December 2026, 984 matched one place; 5 matched two and 8
matched none, and those are left out. Active Texas governments with a website: cities 871 to 881 of 970, towns 170
to 176 of 232, villages 18 to 20 of 22 (most cities already had one from another source).

## Census Government Units websites (#2872)

The Census 2022 Government Units list gives a website for 16,174 general-purpose governments. `int_jurisdiction_websites`
matches them by FIPS (county = state + county, city = state + place, township = state + county + county subdivision) as
`website_source = 'census_cog'`, ranked last. Staging (`stg_census__government_unit`) adds a missing `http://` and
drops social and directory sites and any URL listed for 3 or more units (a management firm or association). Counties,
cities and townships already had nearly all of these websites; the Census source fills the rest. It's also the website
source for special districts (`gold.special_districts`).

## Read next

- [Jurisdiction URL checks](./jurisdiction-url-checks.md)
- [USAGov state and local directories](./usagov-state-local-directories.md)

## Coverage by each state's own class (#2738)

Our split (city, town, county in `jurisdictions`) doesn't match how states classify their governments, and it counts
places that have no government. `gold.jurisdiction_website_coverage` (one row per state, legal class and Census
functional status) uses the state's own class, from the Census LSAD code for places and the legal descriptor at the end
of a county subdivision's name ("Brown township", "Oakland town", "Lincoln plantation"). Census-designated places
(LSAD 57) and nonfunctioning, statistical or fictitious subdivisions have no government, so they're kept out of the
headline.

Active governments with a website, measured 2026-12-09 after the state directory re-crawl and the NY, MN and ND lists
(#2736, #2739):

| Class | Our type | Active governments | With a website | % |
|---|---|---|---|---|
| County | county | 3,063 | 2,993 | 97.7 |
| Parish (LA) | county | 64 | 60 | 93.8 |
| City | city | 10,213 | 7,480 | 73.2 |
| Borough | city | 1,215 | 669 | 55.1 |
| Village | city | 3,709 | 1,887 | 50.9 |
| Town (incorporated place) | city | 4,306 | 2,075 | 48.2 |
| Town (New England, NY, WI county subdivision) | town | 3,557 | 1,284 | 36.1 |
| Charter township (MI) | town | 118 | 5 | 4.2 |
| Township | town | 14,062 | 192 | 1.4 |

Not in the table: 12,528 census-designated places (534 have a website, usually a county or community site) and about
20,000 county subdivisions that aren't active governments. Townships are the gap, mostly in MN, PA, IL, OH, ND, KS, WI,
MI, IN and SD, where most small townships have no website and no state list names one.

Governments still without a website are looked up by hand in Google AI Mode and checked: see
[Google website lookup](google-website-lookup.md).
