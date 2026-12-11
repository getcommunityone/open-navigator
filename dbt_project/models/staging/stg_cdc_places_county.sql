{{ config(materialized='view') }}

/*
    Staging: CDC PLACES 2025 county estimates (#3112). One row per county x measure x value type.
    Types pinned here. location_id is the 5-digit county FIPS; the national row ('US', location_id '59') is kept and
    simply never matches a county jurisdiction. A suppressed estimate has a null data_value.
*/

select
    release::text                                  as release,
    nullif(data_year, '')::integer                 as data_year,
    upper(state_abbr)::text                        as state_abbr,
    state_desc::text                               as state_desc,
    location_name::text                            as county_name,
    location_id::text                              as fips_code,
    measure_id::text                               as measure_id,
    measure::text                                  as measure,
    data_value_type_id::text                       as data_value_type_id,
    data_value_unit::text                          as data_value_unit,
    nullif(data_value, '')::numeric                as value_pct,
    nullif(low_confidence_limit, '')::numeric      as ci_low,
    nullif(high_confidence_limit, '')::numeric     as ci_high,
    nullif(total_pop_18plus, '')::bigint           as population_18plus,
    nullif(data_value_footnote_symbol, '')::text   as footnote_symbol,
    nullif(data_value_footnote, '')::text          as footnote,
    source_url::text                               as source_url,
    fetched_at::timestamp                          as fetched_at
from {{ source('bronze', 'bronze_cdc_places_county') }}
-- One release at a time: a second release loaded into bronze must not duplicate (measure, county) downstream.
where release = (select max(release) from {{ source('bronze', 'bronze_cdc_places_county') }})
