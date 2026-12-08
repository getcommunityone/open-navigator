{{ config(materialized='view') }}

/*
    Staging: Open Publica governments (#2190). One row per government_id.

    `name` is "<place>, <State>" (e.g. "Sacramento County, California"); base_name is the part before the last
    comma, normalised for matching to jurisdictions (lowercase; hyphens become spaces; other punctuation and
    accented letters dropped, so "Prince George's" = "prince georges"; spaces squeezed). state_name is the lowercase
    full state name Open Publica uses ("south carolina"); state_code is added in openpublica_jurisdiction_crosswalk.

    Four-CTE template: source -> renamed -> derived -> final.
*/

with

source as (
    select * from {{ source('bronze', 'bronze_openpublica_government') }}
),

renamed as (
    select
        government_id::text                         as government_id,
        nullif(trim(name), '')::text                as government_name,
        lower(nullif(trim(state), ''))::text        as state_name_lower,
        longitude::double precision                 as longitude,
        latitude::double precision                  as latitude,
        coalesce(categories, '[]'::jsonb)           as categories,
        coalesce(topics, '[]'::jsonb)               as topics,
        ingestion_date::timestamptz                 as ingested_at
    from source
),

derived as (
    select
        *,
        trim(regexp_replace(regexp_replace(translate(lower(
            regexp_replace(government_name, ',[^,]*$', '')), '-', ' '), '[^a-z0-9 ]', '', 'g'), '\s+', ' ', 'g'))::text
            as base_name
    from renamed
),

final as (
    select
        government_id, government_name, base_name, state_name_lower,
        longitude, latitude, categories, topics, ingested_at
    from derived
)

select * from final
