{{
    config(
        materialized='table',
        tags=['silver', 'nonprofits']
    )
}}

/*
Unified Nonprofits — reproducible builder for the (formerly phantom) consolidated
nonprofit table.

Background
----------
`marts/jurisdiction_state_aggregate.sql` and
`intermediate/int_nonprofits_with_county_fips.sql` used to read
`source('bronze','bronze_organizations_nonprofits')` — a physically materialized
table that had NO reproducible dbt builder (it was loaded once by a legacy
script). This model reproduces that table column-for-column from the shard
sources so the consolidated grain is fully owned by dbt.

Build
-----
IRS Business Master File (organizations on the newest IRS list, one row per EIN) is the base; NCCS Core
(its history table, newest year per EIN) is LEFT JOINed on EIN for geographic enrichment
(census_county_name). One row per EIN on both sides, so the join does
not fan out — grain stays one row per IRS EIN.

Columns are named to match the legacy phantom table EXACTLY so the two consumer
models keep identical semantics (counts / revenue / assets unchanged):
  ein, irs_id, org_name, city, state_code, zip_code, ntee_cd,
  irs_asset_amt, irs_income_amt, irs_revenue_amt, census_county_name.

This is intentionally distinct from `int_nonprofits_combined` (which renames
columns to org_name->name, census_county_name->county, revenue_amt->revenue and
layers on GivingTuesday 990 financials) and from `marts/organizations_nonprofits`
(which additionally joins Census ZCTA/postal sources that are not present in
every environment). Keeping this builder dependency-light means the
nonprofits -> jurisdiction_state_aggregate chain builds from the shards alone.
*/

WITH irs_base AS (
    SELECT
        ein,
        id        AS irs_id,
        name      AS org_name,
        city,
        state_code,
        zip_code,
        ntee_cd,
        asset_amt   AS irs_asset_amt,
        income_amt  AS irs_income_amt,
        revenue_amt AS irs_revenue_amt
    FROM {{ source('bronze', 'bronze_organizations_nonprofits_irs') }}
    WHERE ein IS NOT NULL
      -- #3789: only organizations on the newest IRS list. One that left the list keeps its row and older date in
      -- bronze. Before the first dated load every date is null, and every row counts.
      AND irs_list_date IS NOT DISTINCT FROM (
          SELECT max(irs_list_date) FROM {{ source('bronze', 'bronze_organizations_nonprofits_irs') }}
      )
),

nccs_enrichment AS (
    -- #3827: from the history table, newest year per EIN. bronze_organizations_nonprofits_nccs was rebuilt in December
    -- 2026 without its Census columns, so every county came out blank. NCCS drops an EIN's leading zeros; IRS keeps them.
    SELECT DISTINCT ON (lpad(ein, 9, '0'))
        lpad(ein, 9, '0') AS ein,
        census_county_name
    FROM {{ source('bronze', 'bronze_organizations_nonprofits_nccs_history') }}
    WHERE ein IS NOT NULL
    ORDER BY lpad(ein, 9, '0'), org_year_last DESC NULLS LAST, id DESC
)

SELECT
    irs.ein,
    irs.irs_id,
    irs.org_name,
    irs.city,
    irs.state_code,
    irs.zip_code,
    irs.ntee_cd,
    irs.irs_asset_amt,
    irs.irs_income_amt,
    irs.irs_revenue_amt,
    nccs.census_county_name
FROM irs_base irs
LEFT JOIN nccs_enrichment nccs ON irs.ein = nccs.ein
