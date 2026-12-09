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

## Counting coverage

`jurisdictions.is_government` is true when the Census `funcstat` is A (active), B or C (consolidated). Census-designated places and statistical county subdivisions have no government and no website. They are not counted as missing a website.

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

## Fetching Wikidata (#2701)

The Wikidata download (`python -m ingestion.wikidata.download`) and the older scraper client send one honest
User-Agent: `open-navigator/1.0 (https://github.com/getcommunityone/open-navigator; <contact>)`, with the contact taken
from `OPEN_NAVIGATOR_CONTACT_EMAIL`. This follows the Wikimedia User-Agent policy and AGENTS.md, "Scraping".

- `WIKIDATA_USER_AGENT` is optional. A value that doesn't contain `open-navigator` (a browser string, for example) is
  ignored with a warning and the default is used.
- `WIKIDATA_USER_AGENT_POOL` is no longer read: nothing rotates user agents.
- Keep the request rate low (`WIKIDATA_THROTTLE_RATE_PER_SEC=1.0`). A 429 means slow down, not change identity.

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
