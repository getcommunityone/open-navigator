{{ config(materialized='view') }}

/*
    Staging: CDC PLACES 2025 ZIP-area (ZCTA) estimates (#3117). One row per ZCTA x measure x value type.
    location_id is the 5-digit ZCTA. The rows carry no state; survey_zcta_estimate gives each ZCTA its county and
    state. A suppressed estimate has a null value.
*/

select
    release::text                                  as release,
    nullif(data_year, '')::integer                 as data_year,
    location_id::text                              as zcta,
    measure_id::text                               as measure_id,
    data_value_type_id::text                       as data_value_type_id,
    nullif(data_value, '')::numeric                as value_pct,
    nullif(low_confidence_limit, '')::numeric      as ci_low,
    nullif(high_confidence_limit, '')::numeric     as ci_high,
    nullif(total_pop_18plus, '')::bigint           as population_18plus,
    source_url::text                               as source_url,
    fetched_at::timestamp                          as fetched_at
from {{ source('bronze', 'bronze_cdc_places_zcta') }}
-- One release at a time, as for the counties.
where release = (select max(release) from {{ source('bronze', 'bronze_cdc_places_zcta') }})
