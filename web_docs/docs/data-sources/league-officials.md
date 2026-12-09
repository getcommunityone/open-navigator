---
title: League directories of city officials
description: City officials and staff read from state municipal league directories, starting with Texas, and what is kept.
---

# League directories of city officials

Some state municipal leagues publish a public directory of each member city's officials and staff. We read the name,
title and city of people acting in their public role (AGENTS.md, "Privacy and data ethics": officials and staff in
their role are public). We take nothing personal, such as home addresses, personal emails or family.

## Texas Municipal League (#2775)

`python -m ingestion.leagueofcities.tml_tx` reads https://members.tml.org/online/directories/tml_directory.aspx, a
public iMIS directory (no login), 500 rows a page.

- **How:** the grid's own "Next Page" form post, one request at a time at least 3 seconds apart, as `open-navigator`
  with a contact. Every page is cached under `data/cache/leagueofcities/TX/tml_pages/`. A 403, 429 or bot check stops
  the run. The "Next Page" button's control name changes as the pager grows, so it is read from each page.
- **Allowed:** robots.txt on members.tml.org disallows only iMIS internals. The owner checked TML's terms on 9 December
  2026 and approved the read (tml.org itself refused our requests with a 403, so we could not read the terms page).
- **What's kept:** `bronze.bronze_league_official`, one row per directory record: `source` (`tml`), `profile_id` (the
  TML record id), `full_name`, `title`, `state_code`, `municipality_name`, `source_url`, `fetched_at`; PK
  `(source, profile_id, full_name, title)`. `email` and `phone` are empty: the list doesn't show them, and the profile
  pages load their data by JavaScript, which we don't run.

Read 9 December 2026: 21,079 records across 1,535 cities, towns and villages, among them 1,186 mayors, 1,114 city
councilmembers, 871 city secretaries and 431 city managers.

Not yet done: matching each city name to its Census place and adding these people to `contact_official`, which the
site reads. The 1,535 names exceed Texas's roughly 1,220 incorporated places, so some names repeat with different
spellings; the match has to settle that first.

## Read next

- [Jurisdiction website matching](./jurisdiction-website-matching.md)
- [Privacy and data ethics](../development/privacy-and-data-ethics.md)
