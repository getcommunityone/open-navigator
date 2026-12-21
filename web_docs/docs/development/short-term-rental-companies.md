---
title: Short-term rental platform companies
description: How Airbnb, Expedia Group (Vrbo) and Booking Holdings are tracked as organizations and linked to the meetings and decisions that name them.
---

# Short-term rental platform companies

Issue: [#1015](https://github.com/getcommunityone/open-navigator/issues/1015). Added 2026-11-25. Part of the
[short-term rentals story](./topic-stories.md).

## What is tracked

| Company | Brands matched | Match terms | Source (company's own page) |
|---|---|---|---|
| Airbnb | Airbnb | `airbnb` | news.airbnb.com/about-us |
| Expedia Group | Vrbo, HomeAway | `vrbo`, `homeaway` | expediagroup.com/en-us/about-us ("We brought HomeAway and Vrbo into the fold…") |
| Booking Holdings | Booking.com | `booking.com` | bookingholdings.com/brands/booking ("Part of Booking Holdings Inc.…") |

The list is the seed `short_term_rental_companies`. Every row has its website, source URL and a verbatim excerpt.
Add a company only when its own page says what it is.

## How they become organizations

They take the same MDM path as the data center companies:
`stg_short_term_rental_companies__org` → `int_organizations__unioned` → `int_organizations__clustered` →
`mdm_organization`. Each one lands as a national `company` (org_subtype `short_term_rental`).

The satellite `mdm_organization_short_term_rental` has one row per `master_org_id` (PK and FK to `mdm_organization`)
and holds the aliases, match terms, website and source.

**Airbnb.org is not Airbnb.** The organization master already holds "Airbnb Org Inc", the Airbnb.org charity. Its name
normalizes to `airbnb org`, not `airbnb`, so it stays its own organization and is never linked as the company.

## Where they are named

`short_term_rental_company_mention` has one row per (company, meeting video) whose transcript names the company,
and one row per (company, decision) whose record names it (`mention_kind`). Matching uses English full-text on the
match terms, the same `to_tsvector` as transcript and decision search. `evidence` is a verbatim `ts_headline` with
the terms in `<mark>`.

Keys:

- PK `mention_id`.
- FK `master_org_id` → the satellite.
- `event_decision_id` → `event_decision`, asserted by a relationships test because `event_decision` is partitioned.

A brand-name match is a mention, not a claim about the company's role. "Airbnb" in a transcript often means a rental
listed there.

## Where it shows

- `GET /api/short-term-rentals/companies?state=` returns each company's meeting and decision counts and its newest
  mention.
- The short-term rentals story has a **Companies named** row with those counts, a link to search for the brand, and
  the newest quote. The link searches the name marked in that quote, the one actually said (for example "VRBO" for
  Expedia Group, not its first alias "HomeAway", which no meeting says), and the company name when there's no quote
  ([#1043](https://github.com/getcommunityone/open-navigator/issues/1043)).

Both tables are on the public serving list and the prod copy's allow-list.

## Curated news and official pages (#2205)

The `curated_topic_source` seed holds hand-verified news stories and official pages for a topic and a place. Today
it has 4 news stories and 7 official pages on short-term rentals (topic 100003) for Bellingham, Pullman, Pasco,
Seattle, Mason County and Shoreline, Washington. `stg_curated_topic_source` types it and `gold.topic_source` (PK
`url`, FK `jurisdiction_id`, FK `topic_id`) serves it beside the topic's feed news. It is not unioned into
`news_item`, `news_item_jurisdiction` or `news_story`, which the news pipeline owns, and it is not public.

News titles are the headlines read from the article pages; official-page titles are factual descriptions. Items from
the owner's pasted list that were mis-attributed or unverifiable are recorded in issue #2205 and not loaded. Add a row
only for a page someone has opened and read.

## Short-term rental alliances (#2204)

`gold.str_alliance` lists the short-term rental host and owner alliances and associations found in our own
nonprofit master (`mdm_organization`), one row per organization. We do not copy third-party alliance lists: Rent
Responsibly's terms forbid crawlers, scrapers and reproduction, so this list is built only from IRS-registered
nonprofits we already hold.

- **Selection:** a name pattern (short-term rental, vacation rental, vacation home, home sharing, STR alliance or
  association) minus the hand-reviewed false matches in the `str_alliance_exclusion` seed (senior home-sharing
  programs, single rental LLCs, name fragments where STR means Street or Star). Each exclusion carries a reason.
- **Scope:** `local`, `county`, `state`, `regional` or `national`, from the name.
- **Jurisdiction:** state scope links to the state, county scope to the county named, local scope to the city named
  (else the org's dominant city). Regional and national bodies have none. The column is null rather than guessed.
- **Meetings:** `str_meeting_count` and `str_latest_meeting_date` count the recorded meetings on topic 100003
  (Short-term rentals) attached to that jurisdiction. A meeting uses `meeting_video_jurisdiction` when that row
  exists; otherwise it uses the transcript link's place name and state ([#2228](https://github.com/getcommunityone/open-navigator/issues/2228)).
  A state-scope alliance counts every short-term-rental meeting in that state.

Gold only; the table is not in the public serving list.
