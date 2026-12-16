---
title: Search county broaden
description: How Search offers "Include all of &lt;County&gt;" for any city, from the served city-to-county crosswalk (#1181).
sidebar_label: Search county broaden
---

# Search county broaden (#1181)

Search's "Include all of &lt;County&gt;" widened a city search to its county, but only for four hard-coded cities, and was
removed in #1179 (PR #1180). The web app's location context holds a county name but no FIPS, and the county filter
(`county_fips`, `resolve_county_crosswalk` in `api/routes/search_postgres.py`) needs one.

## The lookup

`GET /api/jurisdictions/county-of?state=AL&city=Tuscaloosa` (`api/routes/county_of_city.py`) →
`{state_code, city, county_name, county_fips, matched}`, from `public.jurisdiction_county_crosswalk` (one row per city
or town geoid with its county's 5-digit FIPS; the same table the county filter reads). The city name matches
case-insensitively within the state.

| `matched` | Meaning | Search should |
|---|---|---|
| `one` | One county | Offer "Include all of &lt;county_name&gt;" and send `county_fips` |
| `none` | No city or town of that name in the state | Offer nothing |
| `ambiguous` | The name is a city or town in more than one county | Offer nothing (no county is guessed) |
| `unavailable` | The crosswalk is not published | Offer nothing |

A county row with no name keeps its FIPS (`county_name` null); the toggle then can't name the county, so Search
offers nothing rather than an unnamed scope (web_app/CLAUDE.md: the scope label names the filter).

## Still to build

The Search page: call the lookup for a city scope, show "Include all of &lt;County&gt;" when `matched` is `one` and the county
has a name, send `county_fips`, and name the county in the scope label while it is on (frontend tests for a city with a
county and one without).
