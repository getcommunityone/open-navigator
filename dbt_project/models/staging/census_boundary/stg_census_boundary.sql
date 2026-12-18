{#- Indexes use dbt's indexes config (named per build). A fixed-name "create index if not exists" post_hook is skipped on rebuild while the old table holds the name, and the index is lost with it (#2900). -#}
{{ config(
    materialized='table',
    indexes=[
        {'columns': ['geom'], 'type': 'gist'},
        {'columns': ['layer']},
    ],
    post_hook=[
        "analyze {{ this }}",
    ],
) }}
/*
    Staging: Census cartographic boundary polygons (state, county, place, cousub, and the state senate, state house and
    congressional districts sldu, sldl, cd), newest vintage per layer (#2229, #2753, #4404).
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
),

-- The congressional file has no state abbreviation (STUSPS), only the state FIPS (#4404).
state_codes as (
    select distinct on (state_fips) state_fips, state_code
    from src where layer = 'state' and state_code is not null
    order by state_fips, vintage desc
)

select
    s.layer,
    s.vintage,
    s.geoid,
    s.name,
    s.name_lsad,
    s.state_fips,
    coalesce(s.state_code, sc.state_code) as state_code,
    s.geom
from src as s
inner join newest as n on n.layer = s.layer and n.vintage = s.vintage
left join state_codes as sc on sc.state_fips = s.state_fips
