{{ config(
    materialized='table',
    post_hook=[
        "create index if not exists ix_stg_census_boundary_geom on {{ this }} using gist (geom)",
        "create index if not exists ix_stg_census_boundary_layer on {{ this }} (layer)",
        "analyze {{ this }}",
    ],
) }}
/*
    Staging: Census cartographic boundary polygons (state, county, place, cousub), newest vintage per layer (#2229, #2753).
    Source: U.S. Census Bureau cb_<year>_us_<layer>_500k, public domain, loaded by
    `python -m ingestion.census.boundaries`. Grain: one row per (layer, geoid). Geometry is
    PostGIS MultiPolygon, SRID 4326. For spatial joins only; not served.
    A table with a GIST index (not a view), so joins like alpr_camera use the index.
*/

with src as (
    select * from {{ source('bronze', 'bronze_census_boundary') }}
),

newest as (
    select layer, max(vintage) as vintage from src group by layer
)

select
    s.layer,
    s.vintage,
    s.geoid,
    s.name,
    s.name_lsad,
    s.state_fips,
    s.state_code,
    s.geom
from src as s
inner join newest as n on n.layer = s.layer and n.vintage = s.vintage
