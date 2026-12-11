{{ config(materialized='view') }}

/*
    Staging: Census Household Pulse state tables (#3112). One row per cycle x table x state x column (long form).
    estimate and se are counts of adults as published (null where the cell is '-'). area_label is the postal code
    for the table rows and the state name for the quality_a1 rows (sample counts).
*/

select
    cycle::text              as cycle,
    period_start::date       as period_start,
    period_end::date         as period_end,
    table_id::text           as table_id,
    area_label::text         as area_label,
    column_key::text         as column_key,
    estimate::numeric        as estimate,
    se::numeric              as se,
    source_url::text         as source_url,
    fetched_at::timestamp    as fetched_at
from {{ source('bronze', 'bronze_census_pulse_state') }}
