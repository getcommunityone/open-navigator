---
title: Public service links (311, permits, trash, local code and more)
sidebar_label: Public service links
description: How CommunityOne Navigator records the official page for a common public service, such as a city's 311 line, building permits, trash pickup or local code, from the government's own pages.
---

# Public service links (311, permits, trash, local code and more)

The warehouse table `public_service_link` gives the official page for a common public service where a person lives. Where
we have read that page, it also gives the steps and documents in the page's own words, the fee as the page states it and
the phone number. Every row names the official page it was read from and the day it was read. The help agent's
`get_service` tool reads it ([help agent design](../development/help-agent-design.md), #2294). Issues:
[#2357](https://github.com/getcommunityone/open-navigator/issues/2357) and, for the six services added on
29 December 2026, [#5588](https://github.com/getcommunityone/open-navigator/issues/5588).

## Services

| `service` | What it is | Where its rows come from |
|---|---|---|
| `311` | a city's service request line or portal; `service_name` gives the city's own name for it | read by hand |
| `boat_registration` | a state service, carried on every city, town and county of that state (`scope = 'state'`) | read by hand |
| `local_code` | the government's own laws in one book: its code of ordinances | links found by our survey, or read by hand |
| `permits` | building and other permits | read by hand |
| `business_license` | the license to do business in a place | read by hand |
| `trash` | garbage, trash and recycling pickup | read by hand |
| `short_term_rental` | renting out a home for short stays | read by hand |
| `property_tax` | who to ask about property tax; Alabama's list of county offices is carried on every place in the state | read by hand |

## Rows read by hand

They live in the seed `dbt_project/seeds/public_service_link_curated.csv`, each with its page and `checked_date`.

- **Official pages only.** A third-party "registration help" site is never a source.
- **Steps and fees in the page's words.** `fees_text` is the page's fee wording, and it is empty when the page gives none.
  A fee is never estimated.
- **A page that refuses to be read gets no row.** When an official site answers 403 or shows a bot check, we don't work
  around it. The tool then says the service isn't listed and points to the government's site.
- **A row read by hand always wins** over a found one for the same place and service, and a place's own row wins over its
  state's.
- **Upkeep.** Re-check each row within a year. The API flags a row older than 365 days as `stale`, so the tool shows its
  date and says to check the official site.

## Rows found by our survey

Our [survey of government websites](../development/data-center-meeting-sources.md) saves the links it sees on each
government's own pages. The model `int_public_service_link__found` picks the best one for each place and service. A found
row has the link, its label, the page it was on (`source_url`) and the day we read that page (`checked_date`). It has no
steps, documents, fees or phone.

A link is kept only when all of this holds:

- **It was on the government's own page.** A site that refused us (403, 429 or a bot check) gives no row. A page that says
  "One moment, please..." and reloads itself is a bot check too, and we don't wait it out in a browser.
- **It leads to the government's own website or, for `local_code`, to a known code publisher:** Municode Library, eCode360,
  American Legal, Code Publishing, `municipal.codes`, Municipal Code Online, or the University of Tennessee's municipal
  code library. The whole host has to match, so a look-alike such as `ecode360.com.example.net` is left out.
- **It is that place's.** The publisher's address has to name the place, and the state when the address gives one. If two
  cities or towns get the same address, neither gets a row.
- **It is the general page.** The words of the link must all be ones a general page uses. "Building Permits" is kept.
  "Raffle Permit", "Special Event Permits", "Bulky Item Pickup Permit", dated news, recycling events, files and copies in
  another language are not. For the code, the publisher's front page wins over a section.
- **It is the whole code (`local_code`).** A publisher's other books are left out: zoning, a development code, a charter
  alone, meeting papers, and laws passed but not yet in the code. So is a link to one law ("Read the ordinance"). A page
  on the government's own site counts when its label or its address says it is the code ("Ordinances" that leads to
  `/147/Code-of-Ordinances`).

The address is served as it was on the government's page, with two parts cut:

- **What follows a person or a visit:** a mailing's code for one inbox, an ad click, a session or bot-check number, and a
  `name@` before the site's name.
- **Municode's pointer to one chapter** (`?nodeId=...`). About 60 of the links called "Municipal Code" opened at a chapter
  on animals, taxis or zoning. They now open at the front of the same code.

**We link to the law and never copy or sum it up.** The code publishers' sites refuse automated reads (Municode Library,
eCode360, American Legal and `municipal.codes` each answered 403 on 29 December 2026), so we don't open them. What we
have read is the government's own page that links there.

**A service's found links are served only after a hand check:** 100 picked at random, at least 95% right. The list of
services that passed is `found_services_checked` in `public_service_link.sql`.

| Service | Checked | Result | Served |
|---|---|---|---|
| `local_code` | 29 December 2026: 100 picked at random, 87 could be checked | 86 of 87 right (98.9%) | yes |
| `permits`, `business_license`, `trash`, `short_term_rental` | not yet: the survey has no such links until its next read | none | no |

How the `local_code` check went, in full:

- **Right: 86.** For 70 of them the government's own page still had this link to the publisher, and the address is that
  place's. We checked the government's page, not the publisher's, because the publishers refuse automated reads. The other
  16 were the government's own page or the University of Tennessee's, opened and read.
- **Not right: 1.** The city's page (Marlin, TX) no longer has the link.
- **Couldn't be checked: 13.** Five sites refused or sent us on to a publisher that did, four didn't answer, and four
  weren't opened because the limit was 100 pages.

A second reader then changed the rules listed here and checked 89 other rows the same day, most of them links to a
government's own page, where a mistake is likelier. All 100 rows of the first check are still served, two of them now at
the front of the code.

- **Right: 67 of the 70 that could be checked.** All 16 links to a publisher, and 51 of 54 pages on a government's own
  site.
- **Not right: 3.** Southampton County, VA: our survey had put the address together wrong, and such addresses are now left
  out (51 of 53 without it, 96%). Crystal, MN: the page is gone. Box Elder County, UT: its "County Code" link opens the
  land use code.
- **Couldn't be checked: 19.** Fifteen sites refused or showed a bot check, or their robots.txt says no, and four didn't
  answer.

## Coverage (29 December 2026)

| Service | Cities | Towns | Counties | How |
|---|---|---|---|---|
| `local_code` | 3,699 of 19,474 | 677 of 16,203 | 332 of 3,146 | 4,706 found, on pages read 10 to 18 December 2026 (3,558 at a publisher, 1,148 on the government's own site); Tuscaloosa and Auburn by hand |
| `permits` | 5 (Tuscaloosa, Auburn, Phenix City, Birmingham, Stillwater) | 0 | 0 | by hand |
| `business_license`, `trash`, `short_term_rental` | 2 each (Tuscaloosa, Auburn) | 0 | 0 | by hand |
| `property_tax` | every place in Alabama, from the state's list | | | by hand |
| `311` | 10 (listed below) | 0 | 0 | by hand, 7 December 2026 |
| `boat_registration` | every place in Alabama and Georgia | | | by hand, 7 December 2026 |

- **Many of the largest cities have no `local_code` row yet.** New York, Los Angeles, Phoenix and San Antonio are
  examples. Their sites refused us, or the pages we read had no link to the code.
- **Some pages still link to a publisher's old address** (`www.municode.com/library/...`, `gateway.dll`). Those are left
  out: Los Angeles County, Mobile, Cambridge, Jersey City and Columbus, GA are examples.

**311 and boat registration (7 December 2026).**

| State | 311 | Boat registration |
|---|---|---|
| AL | Tuscaloosa, Birmingham, Huntsville, Mobile | Yes (ALEA Marine Patrol; online renewal and the application form, no fees on the page) |
| GA | Augusta | Yes (Georgia DNR, with fees) |
| MA | Boston, Cambridge, Worcester | Not yet: mass.gov refused automated reads |
| WA | Seattle, Spokane | Not yet: parks.wa.gov and dol.wa.gov refused automated reads |

These cities weren't added: Montgomery, Atlanta and Tacoma (their sites refused automated reads), Savannah (its 311
portal didn't answer) and Springfield, MA (its online request link returned 404).

## Table

- **Grain:** one row per (`jurisdiction_id`, `service`).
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

`GET /api/public-services?jurisdiction_id=&service=` returns `{available, items[], note}`. `service` is one of the eight
names above; leave it out for all of them. With no row, the answer is `available: true` with no items and a note. When the
table isn't published, it's `available: false`. Nothing is filed or submitted for anyone.

## Refresh

Edit the seed, then:

```bash
cd dbt_project
dbt build --select public_service_link_curated stg_jurisdiction_page_link int_public_service_link__found public_service_link
```

## Reading the sites again for permits, licenses, trash and rentals

This hasn't been run. The survey now knows these four kinds of page, and `--links-only` renews just those links from each
government's home page. The other links and the meeting sources stay as they are.

- **How many:** 19,754 sites that answered last time (12,104 cities, 5,265 townships, 2,385 counties), one page each.
- **How long:** the full survey, up to 11 pages a site, read 2,000 to 2,800 governments an hour on 18 December 2026. At
  that speed it takes 7 to 10 hours. One page a site should be faster. Check the speed after the first hour.
- **Cost:** no model and no money.
- **Order:** largest places first. `--skip N` carries on a run that stopped.

```bash
python -m scrapers.discovery.survey_meeting_sources --links-only --types municipality,county,township --batch 200 --apply
```

After it, check 100 random links for each service by hand. Add the ones that pass to `found_services_checked`, then
rebuild.
