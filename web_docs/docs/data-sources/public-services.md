---
title: Public service links (311, boat registration)
sidebar_label: Public service links
description: How CommunityOne Navigator records where and how to use a common public service, such as a city's 311 line or a state's boat registration, from the government's own pages.
---

# Public service links (311, boat registration)

The warehouse table `public_service_link` says how to use a common public service where a person lives: the official
portal, the steps and documents in the page's own words, the fee as the page states it, the phone number, the
official page it was read from and the date it was checked. The help agent's `get_service` tool reads it
([help agent design](../development/help-agent-design.md), #2294). Issue:
[#2357](https://github.com/getcommunityone/open-navigator/issues/2357).

## Services

The owner approved the starting list on 2026-12-07:

- **`311`:** a city's service request line or portal (potholes, missed trash, code issues). Some cities name it
  differently (Huntsville Connect; Seattle's Customer Service Bureau); `service_name` gives the city's own name.
- **`boat_registration`:** a state service. The state's row is carried on every city, town and county of that state
  (`scope = 'state'`).

## Where the rows come from

Each row is read by hand from the government's own site and dated (`checked_date`). The list lives in the seed
`dbt_project/seeds/public_service_link_curated.csv`.

- **Official pages only.** A third-party "registration help" site is never a source.
- **Steps and fees in the page's words.** Steps follow the page's wording closely. `fees_text` is the page's fee
  wording, and it is empty when the page gives none. A fee is never estimated.
- **A page that refuses to be read gets no row.** When an official site answers 403 or shows a bot check, we don't
  work around it. The tool then says the service isn't listed and points to the government's site.
- **Upkeep.** Re-check each row within a year. The API flags a row older than 365 days as `stale`, so the tool shows
  its date and says to check the official site.

## Coverage (2026-12-07)

| State | 311 | Boat registration |
|---|---|---|
| AL | Tuscaloosa, Birmingham, Huntsville, Mobile | Yes (ALEA Marine Patrol; online renewal and the application form, no fees on the page) |
| GA | Augusta | Yes (Georgia DNR, with fees) |
| MA | Boston, Cambridge, Worcester | Not yet: mass.gov refused automated reads |
| WA | Seattle, Spokane | Not yet: parks.wa.gov and dol.wa.gov refused automated reads |

These cities weren't added: Montgomery, Atlanta and Tacoma (their sites refused automated reads), Savannah (its 311
portal didn't answer) and Springfield, MA (its online request link returned 404).

## Table

- **Grain:** one row per (`jurisdiction_id`, `service`). A place's own row wins over its state's.
- **Primary key:** `public_service_link_id` = md5(`jurisdiction_id`|`service`).
- **Foreign key:** `jurisdiction_id` → `jurisdictions`.
- **Columns:**
  - `service`, `service_name`, `scope` (`local` or `state`)
  - `portal_url`: null when no portal was checked
  - `steps`, `documents` (text[])
  - `fees_text`, `phone`, `notes`
  - `source_url`, `checked_date`
  - `state_code`, `state`

## API

`GET /api/public-services?jurisdiction_id=&service=` returns `{available, items[], note}`. With no row, the answer
is `available: true` with no items and a note. When the table isn't published, it's `available: false`. Nothing is
filed or submitted for anyone.

## Refresh

Edit the seed, then:

```bash
cd dbt_project
dbt build --select public_service_link_curated public_service_link
```
