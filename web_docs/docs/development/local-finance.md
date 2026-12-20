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
- **Year:** the latest fiscal year loaded for the government, sent as a string (`fiscal_year`, CLAUDE.md "Calendar
  Years"). When #3470 was opened, Tuscaloosa was fiscal year 2023 (direct expenditure $240.2M).
- **Asking for a year (2026-12-16):** the optional `year` parameter (4 digits, for example `year=2024`) serves that
  fiscal year. Every step of the city, county, state cascade looks only at that year. With no row for it anywhere the
  answer is a 404 that names the year, never another year's figures. A `year` that isn't 4 digits is a 400. The `note`
  then reads "Fiscal year 2024, as asked." instead of "Latest available data". `/api/local-finance/combined` doesn't
  take `year` yet. Tests: `tests/test_api_local_finance_year_3470.py`.
- **Spending areas:** `categories`, from `public.jurisdiction_finance_category`. These are our own broad groups (for
  example Public Safety, Administration & Government), each with its amount and `share_pct` of direct expenditure.
- **Missing values:** a missing figure is JSON `null`, never 0. A place with no figures of its own falls back to the
  state with `matched: false`.

**Levels a page can ask for (#4877).** `level=city` needs a `city`, `level=county` a `county`, and
`level=school_district` one of the two; without them the API answers 400. The money modal asks only for the levels its
place can name (`canFetchFinanceLevel` in `web_app/src/utils/localFinanceLevel.ts`). A county page, which has no city,
never asks for the city level and shows that level as having no data, so `/jurisdiction/01125/money` makes no failed
request.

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

## State income tax for the money modal (#353)

The money modal's bill covers local property tax, sales tax and fees. #353 adds a "State income tax" line from the
reader's income slider. This needs a sourced bracket table that isn't loaded yet; the route that reads it is built.

**Table contract (cloud worker 2, 2026-12-16):** `public.state_income_tax_bracket`, one row per state, tax year, filing
status and bracket.

| Column | Type | Notes |
|---|---|---|
| `state_code` | text | 2-letter; FK to the state reference |
| `state` | text | full name |
| `tax_year` | integer | |
| `filing_status` | text | `single` or `married_joint` |
| `bracket_floor` | numeric | taxable income in dollars where the rate starts; the first bracket is 0 |
| `rate_pct` | numeric | 4.5 = 4.5% |
| `standard_deduction` | numeric, null | the state's own, repeated on each row of the schedule |
| `personal_exemption` | numeric, null | the same |
| `source` | text | for example the Tax Foundation's annual state income-tax table |

PK (`state_code`, `tax_year`, `filing_status`, `bracket_floor`). A state with no tax on wages is one row with
`bracket_floor` 0 and `rate_pct` 0.

**Route:** `GET /api/local-finance/state-income-tax?state=AL&income=65000[&filing_status=single][&year=2026]`
(`api/routes/state_income_tax.py`).

- It takes income minus the standard deduction and personal exemption, then applies each bracket to the part of the
  income inside it. It answers `estimated_tax` and `effective_rate_pct`, with the brackets, `tax_year` (a string), the
  source and a note.
- A state with only a 0% bracket answers `estimated_tax: 0` and `no_income_tax: true`, so the modal shows "No state
  income tax" ($0, labelled).
- No rows for the state, or the table not loaded, is a 404. The modal hides the line and shows no placeholder.
- The estimate covers wages only: credits, local income taxes, itemized deductions and phase-outs are left out, and the
  note says so. The income is used for one calculation and never stored or logged.
- Tests: `tests/test_api_state_income_tax_353.py`.

**The modal line (2026-12-16).** `MoneyGameModal.tsx` ("estimate" stage) asks the route for the reader's income
once the income slider has rested for 0.4 seconds (`fetchStateIncomeTax` in `web_app/src/api/localFinance.ts`), and
`web_app/src/lib/stateIncomeTaxLine.ts` turns the answer into the line:

- With an estimate, "State income tax" joins the bill as its own colour in the donut and the legend, counts in the
  total, and the share sentence says "going to state and local government". The footnote names the tax year, the
  filing status, the effective rate and the source.
- A no-income-tax state shows "State income tax · $0 (none in this state)" in the legend and adds nothing to the total.
- A 404 (no brackets loaded for the state, which is every state until the table is loaded) hides the line. So does an
  empty income slider.
- **Decision (cloud worker 6, 2026-12-16):** the modal asks with `filing_status=single`, and the footnote says
  "filing single". A filing-status choice would add a control for a figure most readers only glance at; it can come
  later if readers ask.
- Tests: `web_app/src/lib/stateIncomeTaxLine.test.ts`, `web_app/src/api/stateIncomeTax.test.ts`.

Still to do for #353:

- Load the sourced table to bronze and model `state_income_tax_bracket` in dbt (ingestion run and dbt rebuild).

## Still to do (#3470)

These need an ingestion run and a dbt rebuild on the warehouse:

- Load the 2024 Census of Governments finance file, and keep every year in `public.jurisdiction_finance`. The grain
  is one row per (`jurisdiction_id`, `fiscal_year`), with PK on both and `fiscal_year integer`.
- Serve the Census's own line items in `public.jurisdiction_finance_category` beside our groups, with
  `category_source` = `census_line` or `grouped`. The line items are police, fire, streets and highways, parks, water,
  sewer and debt outstanding.
- ~~Add a `year` parameter to `/api/local-finance`.~~ Done 2026-12-16 (see "Asking for a year" above). It changes
  nothing a reader sees until the mart keeps more than one year.
- Add a test that checks Tuscaloosa's 2023 and 2024 totals and the six line items against the Census source values.
