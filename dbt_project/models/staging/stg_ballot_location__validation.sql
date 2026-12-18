{{ config(materialized='view') }}

/*
    Staging: ballot-location known-answer checks (#2110), one row per (scope, past measure).

    Reads bronze.bronze_ballot_location_validation, landed by
    `python -m ingestion.ballot_locations.load_bronze` from the files
    `python -m ingestion.ballot_locations.validate` writes. Parses the scope
    ("state:AL" or "county:AL:Jefferson") into its level, state_code and county
    name, and casts the election year to integer.
*/

with

source as (
    select * from {{ source('bronze', 'bronze_ballot_location_validation') }}
),

final as (
    select
        scope,
        split_part(scope, ':', 1)                                         as scope_level,
        upper(split_part(scope, ':', 2))                                  as state_code,
        case
            when split_part(scope, ':', 1) = 'county'
                then nullif(btrim(substr(scope, length('county:XX:') + 1)), '')
        end                                                               as county_name,
        measure_key,
        title,
        label,
        election_year::integer                                            as election_year,
        matched,
        url,
        how,
        passage,
        chosen_url,
        passes_bar,
        bar,
        checked_at
    from source
    where split_part(scope, ':', 1) in ('state', 'county')
)

select * from final
