{{ config(materialized='view', tags=['staging', 'loc', 'place_loc_name']) }}

/*
    stg_loc__name_authority (#4756): Library of Congress name authority records that still resolve (HTTP 200), have a
    heading and are geographic authority records. A deprecated or redirected ID, or one that isn't a place heading,
    drops out here; bronze keeps it.
*/

select
    loc_id,
    btrim(heading)                                                          as loc_name,
    ('https://id.loc.gov/authorities/names/' || loc_id)::text               as loc_url,
    fetched_at
from {{ source('bronze', 'bronze_loc_name_authority') }}
where http_status = 200
  and nullif(btrim(heading), '') is not null
  and record_types @> array['Geographic', 'Authority']::text[]
