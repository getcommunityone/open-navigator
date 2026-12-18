{{ config(materialized='table', tags=['survey', 'serving'],
          indexes=[{'columns': ['measure_id', 'state_code', 'county_fips']}]) }}

/*
    One row per survey measure x ZIP area (ZCTA) (#3117): the published CDC PLACES estimate for the ZIP area, for the
    survey map's county drill-in. PLACES gives no state for a ZCTA, so each one takes the county that holds most of its
    homes in the HUD ZIP-county crosswalk (largest residential ratio, then total ratio, then county FIPS). A ZCTA the
    crosswalk doesn't list (36 in the 2025 release) has no county and is not served. A ZCTA with no published
    estimate has no row: nothing is filled in. ZCTAs are the Census's approximations of ZIP codes.
*/

with places as (
    select 'cdc-places-2025-access2'::text as measure_id, zcta, value_pct, ci_low, ci_high
    from {{ ref('stg_cdc_places_zcta') }}
    where measure_id = 'ACCESS2' and data_value_type_id = 'CrdPrv' and value_pct is not null
),

zcta_county as (
    select distinct on (zip)
        trim(zip)::text    as zcta,
        trim(county)::text as county_fips
    from {{ source('bronze', 'bronze_jurisdictions_zip_county') }}
    where nullif(trim(county), '') is not null
    order by zip, res_ratio desc nulls last, tot_ratio desc nulls last, county
),

states as (
    select fips_code, state_code, state_name
    from {{ ref('jurisdictions') }}
    where jurisdiction_type = 'state'
)

select
    p.measure_id::text              as measure_id,
    p.zcta::text                    as zcta,
    zc.county_fips::text            as county_fips,
    st.state_code::text             as state_code,
    st.state_name::text             as state,
    round(p.value_pct, 2)::numeric(5,2) as value_pct,
    round(p.ci_low, 2)::numeric(5,2)    as ci_low,
    round(p.ci_high, 2)::numeric(5,2)   as ci_high
from places as p
join zcta_county as zc on zc.zcta = p.zcta
join states as st on st.fips_code = left(zc.county_fips, 2)
where p.measure_id in (select measure_id from {{ ref('survey_measure') }})
