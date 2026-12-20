{{ config(
    materialized='table',
    tags=['marts', 'jurisdictions'],
    pre_hook=["{{ bootstrap_loader_bronze('bronze_civic_jurisdiction', 'civic_jurisdiction') }}"],
    post_hook=["{{ guard_no_shrink() }}"]
) }}

/*
    public.civic_jurisdiction — OCD/Popolo civic jurisdictions served to the API (#619).
    One row per legacy_id. Grain and served columns stay as they were when the table
    was loaded outside dbt. `state` is the 2-letter code, matching the current served
    table (this wrap adds no columns). The pre-hook lands bronze first.
*/

select
    legacy_id::integer as legacy_id,
    name::text as name,
    classification::varchar as classification,
    state::varchar as state,
    county::varchar as county,
    geoid::varchar as geoid,
    fips_code::varchar as fips_code,
    population::integer as population,
    area_sq_miles::numeric as area_sq_miles,
    source::varchar as source,
    updated_at::timestamptz as updated_at,
    id::varchar as id,
    created_at::timestamptz as created_at,
    extras::jsonb as extras,
    url::varchar as url,
    division_id::varchar as division_id,
    latest_bill_update::timestamptz as latest_bill_update,
    latest_people_update::timestamptz as latest_people_update
from {{ source('bronze', 'bronze_civic_jurisdiction') }}
