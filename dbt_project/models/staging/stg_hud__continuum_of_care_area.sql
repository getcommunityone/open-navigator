{{ config(materialized='view') }}

/*
    Staging: HUD Continuum of Care areas (#2355). One row per CoC code in the newest load.
    Source: bronze.bronze_hud_coc_area (python -m ingestion.hud.continuum_of_care). A code HUD has retired keeps its older
    loaded_at in bronze and is left out here.
*/

select
    coc_code::text        as coc_code,
    coc_name::text        as coc_name,
    left(coc_code, 2)     as state_code,
    geom,
    layer_edited_on::date as area_updated_on,
    source_url::text      as source_url
from {{ source('bronze', 'bronze_hud_coc_area') }}
where loaded_at = (select max(loaded_at) from {{ source('bronze', 'bronze_hud_coc_area') }})
