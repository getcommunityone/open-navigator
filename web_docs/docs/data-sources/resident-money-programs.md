---
title: Resident money programs, incentives and licenses
sidebar_label: Resident money programs
description: Warehouse table and API for resident-facing tax incentives, deductions, rebates, public programs, short-term rental licenses/fees, and boat/firearm licenses.
---

# Resident money programs, incentives and licenses

The warehouse table `public.resident_money_program` records official local and state programs residents and small
businesses can check:

- **Tax incentives, deductions, rebates and public programs** (`incentive_or_rebate`, `deduction_or_credit`,
  `public_program`) — e.g. e-bike rebates, small business recovery funds, bond-backed housing programs.
- **Short-term rental licenses and fees** (`short_term_rental`) — e.g. Airbnb / Vrbo registration, renewal fees and
  local lodging tax requirements.
- **Boat and firearm licenses** (`boat_license`, `gun_license`) — tagged with `sections = ['money', 'entertainment']`
  so they appear in **both** the town's Money section (`/jurisdiction/:id/money`) and its Events &amp; Entertainment
  section (`/jurisdiction/:id/events`).

## Grain and keys

- **Grain:** one row per (`jurisdiction_id`, `program_key`).
- **Primary key:** `resident_money_program_id` = `md5(jurisdiction_id || '|' || program_key)`.
- **Foreign key:** `jurisdiction_id` → `jurisdictions.jurisdiction_id`.
- **Scope:** A seed row with no `jurisdiction_id` is a state program (`scope = 'state'`) carried onto every city, town
  and county in that state. A local row (`scope = 'local'`) wins over a state row for the same `program_key`.

## Neutrality

All titles, summaries and notes use plain, measured wording in accordance with `AGENTS.md` ("Nonprofit and neutral").
Both UI sections display `NEUTRAL_LINE`. Official government sources only; fees and rebate amounts are never estimated.

## API

`GET /api/money-programs?jurisdiction_id=&section=` returns `{ available, items[], note }`. `section` may be `money`
or `entertainment` (or omitted for all). When the table is not yet published, it returns HTTP 200 with
`available: false`. When a place has no checked rows, it returns `available: true`, `items: []` and a neutral note.

## Source seed and rebuild

Edit `dbt_project/seeds/resident_money_program_curated.csv`, then:

```bash
cd dbt_project
dbt build --select resident_money_program_curated resident_money_program
```

## Initial coverage (checked 2026-12-21)

- **Atlanta, GA (`atlanta_1304000`):** Atlanta E-Bike Rebate Program (Atlanta Regional Commission) and the City of
  Atlanta Recovery Fund for small businesses (Invest Atlanta; applications are closed).
- **Georgia (statewide):** Georgia boat registration (reused from `public_service_link_curated`, checked 2026-12-07;
  `money|entertainment`), Georgia Weapons Carry License (`money|entertainment`).
- **Alabama (statewide):** Alabama boat registration (reused from `public_service_link_curated`, checked 2026-12-07;
  `money|entertainment`).

**Not listed yet:** Atlanta's short-term rental license and its Affordable Housing Trust Fund. The city's website refused
our automated read (HTTP 403) on 2026-12-21, so a person has to open those pages before we show a fee or an amount. A row
needs the exact official page that states it: a home page is not a source.
