---
sidebar_position: 8
displayed_sidebar: developersSidebar
title: Texas Municipal League directory
---

# Texas Municipal League directory

City profiles and city officials for Texas, from the [TML directory](https://directory.tml.org/). We found it through the Texas link on [usa.gov/local-governments](https://www.usa.gov/local-governments) (see the USAGov directories page). Texas had about 30 rows in our league table against about 1,200 cities, so this fills the largest gap in Texas officials.

## What it holds

Each member city has a public profile (`/profile/city/<id>`) with its website, county, region, population, government type, year incorporated, fiscal year start, council meeting day, and city hall address and phone. The profile lists its officials (mayor, council members by district, city manager, city secretary, city attorney, police chief and others). Each official links to `/profile/individual/<id>`, which repeats the city hall address and phone.

Officials only. We keep the city hall contact the directory publishes and add nothing about the person: no email, home address or other enrichment.

## How we collect it

The directory has no list of all cities, so the crawler searches each of the 254 Texas counties by name (from `public.jurisdictions`) and collects the city links.

```bash
python -m scrapers.tml.directory --counties Cass      # one county
python -m scrapers.tml.directory --limit 5 --skip-individuals
python -m scrapers.tml.directory                      # all 254 counties (hours)
python -m ingestion.tml.directory                     # cache -> bronze
```

- Identifies as `open-navigator`, one request at a time, at least 2 seconds apart; stops on a 403, a 429 or a bot-check page. robots.txt disallows only `/admin`.
- HTML is cached under `data/cache/tml/` (`search/`, `city/`, `individual/`), and a re-run skips pages already cached.

## Tables

| Table | Grain | Primary key |
|---|---|---|
| `bronze.bronze_tml_city` | one row per city profile | `tml_city_id` |
| `bronze.bronze_tml_official` | one row per city, individual and title | `tml_city_id`, `tml_individual_id`, `title` |

`stg_tml__official` feeds a fourth leg of `contact_official` (id `tml:<individual_id>`, office `government`, city hall phone, no email).
