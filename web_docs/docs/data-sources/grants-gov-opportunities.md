---
title: Grants.gov funding opportunities
sidebar_label: Grants.gov opportunities
description: How Open Navigator loads open federal funding opportunities from Grants.gov, tags each with the eligibility and funding-category codes it matches, and flags rows that are no longer open.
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
