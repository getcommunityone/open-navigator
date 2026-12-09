---
title: League directories of city officials
description: "City officials and staff read from state municipal league directories, starting with Texas: how they reach the site and what is kept."
---

# League directories of city officials

Some state municipal leagues publish a public directory of each member city's officials and staff. We read the name,
title and city of people acting in their public role (AGENTS.md, "Privacy and data ethics": officials and staff in
their role are public). We take nothing personal, such as home addresses, personal emails or family.

## Texas Municipal League

Texas officials reach the site through the directory crawl from #2520, loaded in full on 9 December 2026 (#2809):

1. `python -m scrapers.tml.directory` searches https://directory.tml.org/ by each Texas county, then caches each city
   profile and each official's page under `data/cache/tml/` (2 seconds apart, `open-navigator`, resumable; robots.txt
   disallows only `/admin`). The full crawl has 253 county searches, 1,209 city profiles and 20,604 official pages.
2. `python -m ingestion.tml.directory` loads `bronze.bronze_tml_city` (one row per city: website, county, city hall
   address and phone, population, government type) and `bronze.bronze_tml_official` (one row per city, official and
   title; the phone and address are the city hall's, as the directory publishes them).
3. `stg_tml__official` feeds the `tml` leg of `contact_official` (`id = 'tml:' || individual id`), which the API's
   leaders search reads.

Loaded 9 December 2026: 1,209 cities (997 with a website) and 20,815 officials; `contact_official` serves 20,815 Texas
officials across 1,208 cities. Before this load only 54 cities had been loaded, although the crawl had finished: its
cache sat in an old worktree. City websites don't yet count toward website coverage (#2824).

### Superseded list reader (#2775)

`python -m ingestion.leagueofcities.tml_tx` reads the other TML directory, the iMIS grid at
https://members.tml.org/online/directories/tml_directory.aspx (21,079 records: name, title, city; no contacts), into
`bronze.bronze_league_official`. Nothing served reads it, and the directory crawl above covers the same people with
more fields, so it is to be retired (#2825).

## Read next

- [Jurisdiction website matching](./jurisdiction-website-matching.md)
- [Privacy and data ethics](../development/privacy-and-data-ethics.md)
