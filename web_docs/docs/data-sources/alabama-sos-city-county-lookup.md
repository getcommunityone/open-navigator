---
title: "Alabama Secretary of State city-county lookup"
description: "County offices (probate judge, circuit clerk, board of registrars, absentee election manager, sheriff) with officeholder, courthouse addresses and phone, from the Alabama Secretary of State."
tags: [officials, county, alabama, directories]
---

# Alabama Secretary of State city-county lookup

**Source:** [Alabama Secretary of State, County Official Lookup](https://www.sos.alabama.gov/city-county-lookup).
Public record published by the Alabama Secretary of State. Cite as: *Alabama Secretary of State, "City-County Lookup,"
https://www.sos.alabama.gov/city-county-lookup, retrieved 2026-12-08.*

## What it lists

For each of the 67 counties: the office, the officeholder (blank for some, such as the Board of Registrars), the
physical and mailing address (the courthouse), the county and the office phone. These are official office
contacts, not private persons.

| Page | Offices |
| --- | --- |
| `/city-county-lookup/probate-judges` | Judge of Probate |
| `/city-county-lookup/circuit-clerk` | Circuit Clerk |
| `/city-county-lookup/bor` | Board of Registrars |
| `/city-county-lookup/absentee-election-manager` | Absentee Election Manager (Bessemer and Birmingham divisions of Jefferson County listed separately) |
| `/city-county-lookup/counties` then `/city-county-lookup/<county>` | all of the above plus Sheriff |

The `cities` pages repeat their county's offices, so they are not fetched. The lookup has no pagination: each
page is one list.

## How it loads

| Step | Where |
| --- | --- |
| Reader | `scrapers.al_sos.lookup` (parses the pages, polite fetch, HTML cached in `data/cache/al_sos/`) |
| Loader | `python -m ingestion.al_sos.lookup [--dry-run] [--refresh]` |
| Politeness | identifies as `open-navigator`; robots.txt honoured; one request at a time, 2 seconds apart; stops on 403 or 429 |
| Bronze | `bronze.bronze_al_sos_office`, primary key `office_id` (sha1 of page, office title, county and physical address), upserted |

An office shown on both an aggregate page and its county page is kept once per page (the page is part of the key).

## Where it shows

`stg_al_sos__office` keeps one row per person and office, and `contact_official` serves them with ids that start `al_sos:`
(#2554): judges of probate, circuit clerks, absentee election managers and sheriffs, with the office phone and the county's
website. Offices that name nobody, which is every Board of Registrars, aren't served as people. The courthouse addresses
stay in bronze. `assert_al_sos_offices_served` checks that each one is served once, under a county we list.
