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

## Fetching Wikidata (#2701)

The Wikidata download (`python -m ingestion.wikidata.download`) and the older scraper client send one honest
User-Agent: `open-navigator/1.0 (https://github.com/getcommunityone/open-navigator; <contact>)`, with the contact taken
from `OPEN_NAVIGATOR_CONTACT_EMAIL`. This follows the Wikimedia User-Agent policy and AGENTS.md, "Scraping".

- `WIKIDATA_USER_AGENT` is optional. A value that doesn't contain `open-navigator` (a browser string, for example) is
  ignored with a warning and the default is used.
- `WIKIDATA_USER_AGENT_POOL` is no longer read: nothing rotates user agents.
- Keep the request rate low (`WIKIDATA_THROTTLE_RATE_PER_SEC=1.0`). A 429 means slow down, not change identity.

## Read next

- [Jurisdiction URL checks](./jurisdiction-url-checks.md)
- [USAGov state and local directories](./usagov-state-local-directories.md)
