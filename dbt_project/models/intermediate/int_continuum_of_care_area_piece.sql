{{ config(
    materialized='table',
    indexes=[{'columns': ['geom'], 'type': 'gist'}],
    post_hook=["analyze {{ this }}"],
) }}

/*
    HUD Continuum of Care areas cut into small pieces, with a spatial index (#2355).
    Grain: many rows per coc_code; pieces of one area never overlap. A statewide area has tens of thousands of corners, and
    without the pieces and the index the overlap in continuum_of_care_jurisdiction takes many minutes.
*/

select coc_code, ST_Subdivide(geom, 128) as geom
from {{ ref('stg_hud__continuum_of_care_area') }}
