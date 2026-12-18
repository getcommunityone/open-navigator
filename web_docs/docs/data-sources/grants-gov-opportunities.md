---
title: Grants.gov funding opportunities
sidebar_label: Grants.gov opportunities
description: How CommunityOne Navigator loads open federal funding opportunities from Grants.gov, tags each with the eligibility and funding-category codes it matches, and flags rows that are no longer open.
---

# Grants.gov funding opportunities

The warehouse table `public.grant_opportunity` lists federal funding opportunities that are forecasted or open for
applications ("what is available now"). It is a different table from `public.grant`, the historical IRS 990 Schedule I
grants ("who got funded"). Issue: [#2834](https://github.com/getcommunityone/open-navigator/issues/2834).

## Source and terms

Grants.gov Search2 API (`https://api.grants.gov/v1/api/search2`), no key needed. Grants.gov data is public US
government data. The loader identifies as `open-navigator`, sends one request at a time at least one second apart, and
stops on a 403 or 429 without retrying.

## How rows are tagged

A Search2 result carries neither its eligibility nor its funding category, so the loader tags by filtering:

1. One call reads the facet lists (`eligibilities`, `fundingCategories`: `value`, `label`, `count`).
2. It pages through every open (`forecasted|posted`) opportunity once.
3. For each eligibility code, then each funding-category code, it pages through the open opportunities filtered by that
   code and records the ids.
4. Each opportunity gets every code whose sweep returned it, in `eligibility_codes` and `funding_category_codes`
   (empty array when none). Codes carry labels in the seeds `grants_gov_eligibility` and `grants_gov_funding_category`.

Useful codes: eligibility `12` is 501(c)(3) nonprofits and `13` is other nonprofits; category `ELT` is education and
employment and training, and `BC` is business and commerce.

## Open and closed

Each refresh stamps every row it returns with one `fetched_at`. A row is `is_open` when it carries the newest
`fetched_at`, its status is forecasted or posted, and its close date has not passed. Rows a later refresh no longer
returns are kept, with `is_open` false. Nothing is deleted.

## Refresh

```bash
python -m ingestion.grants_gov.bronze --open --tag-codes --seeds-dir dbt_project/seeds
cd dbt_project
dbt seed --select grants_gov_eligibility grants_gov_funding_category
dbt build --select stg_grants_gov__opportunity grant_opportunity
```

About 30 requests, a minute or two. Source code: `packages/ingestion/src/ingestion/grants_gov/`.

## Workforce grants for nonprofits (#2835)

`GET /api/funding/grants?audience=nonprofit&topic=jobs-and-workforce` feeds the "Grants for nonprofits" list on the home
page's Jobs and workforce story. Only those two parameter values are accepted (anything else is a 422). It reads the
public schema only: `public.grant_opportunity` and `public.grants_workforce_keyword`.

An opportunity is listed when it is open (`is_open`), its `eligibility_codes` include 12, 13 or 99 (nonprofits, or
unrestricted), and any of these holds:

| `match_reason` | Rule |
| --- | --- |
| `category` | `funding_category_codes` include `ELT` or `BC` |
| `agency` | `agency_code` starts with `DOL` |
| `aln` | `aln` starts with `17.` |
| `keyword` | the title contains a phrase from the seed `grants_workforce_keyword` (case-insensitive) |

`match_reason` is the first rule that applies, in that order, and the tile shows it as the evidence for the match. Results
are ordered by `close_date` (soonest first, no deadline last), capped at 50. The response is
`{as_of, items: [{opportunity_id, title, agency_name, close_date, external_url, match_reason}]}`, where `as_of` is the
latest `fetched_at` (ISO string, or `null` when the table is empty).

The keyword seed (`dbt_project/seeds/grants_workforce_keyword.csv`, primary key `keyword`) is deliberately specific: a bare
"career" or "training" pulls research fellowships. It is built into `gold` and served as a public view by
`publish_public_serving`. Add a phrase only after checking it against real open titles.
In production, both tables are on the mirror's allow-list (`CIVIC_SERVING` in
`packages/hosting/src/hosting/neon/sync_public_to_neon.py`, #2884), so the next publish copies them with the rest. Only the owner
runs that publish.
