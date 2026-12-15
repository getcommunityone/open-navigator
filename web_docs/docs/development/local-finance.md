---
title: Local finance - years, line items and where the money goes
description: What /api/local-finance serves (the source, the fiscal year, the spending groups), the plain "Where the money goes" table beside the Money game, and what #3470 still needs for the 2024 Census of Governments.
sidebar_label: Local finance
---

# Local finance: years, line items and where the money goes

The governed page for town finance on the site (#3470). It covers what we serve, how it shows up, and what is still
missing.

## What we serve today

`GET /api/local-finance?state=&city=&county=` (`api/routes/local_finance.py`) answers for the government that best
matches the place: city, then county, then state.

- **Source:** U.S. Census Bureau, Annual Survey of State & Local Government Finances and Census of Governments, via the
  Tax Policy Center. The response carries it as `source`.
- **Year:** one fiscal year per government, the latest loaded, sent as a string (`fiscal_year`, CLAUDE.md "Calendar
  Years"). On 2026-12-14 that was fiscal year 2023 for Tuscaloosa (direct expenditure $240.2M).
- **Spending areas:** `categories`, from `public.jurisdiction_finance_category`. These are our own broad groups (for
  example Public Safety, Administration & Government), each with its amount and `share_pct` of direct expenditure.
- **Missing values:** a missing figure is JSON `null`, never 0. A place with no figures of its own falls back to the
  state with `matched: false`.

## Where the money goes (the table)

On the home page, once a place is set, a plain table sits under the Money game card
(`web_app/src/components/WhereTheMoneyGoes.tsx`, 2026-12-15).

- **Rows:** area, amount and share, largest first, from `categories`.
- **Under the table:** the fiscal year, the direct spending total and the source.
- **Missing values:** a missing share shows "—". With no categories, the table says "No spending breakdown is
  available for this government yet" and draws no rows.
- **State fallback:** when the API falls back to the state for a city or county, the heading names the state, and a
  line says the place's own figures aren't loaded yet. The label always matches the data.

It reads the same API as the Money game and adds no new figure.

## Still to do (#3470)

These need an ingestion run and a dbt rebuild on the warehouse:

- Load the 2024 Census of Governments finance file, and keep every year in `public.jurisdiction_finance`. The grain
  is one row per (`jurisdiction_id`, `fiscal_year`), with PK on both and `fiscal_year integer`.
- Serve the Census's own line items in `public.jurisdiction_finance_category` beside our groups, with
  `category_source` = `census_line` or `grouped`. The line items are police, fire, streets and highways, parks, water,
  sewer and debt outstanding.
- Add a `year` parameter to `/api/local-finance`. It means nothing until more than one year is kept.
- Add a test that checks Tuscaloosa's 2023 and 2024 totals and the six line items against the Census source values.
