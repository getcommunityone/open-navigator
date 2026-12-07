/*
    Staging: Census cartographic boundary polygons (state, county, place), newest vintage per layer (#2229).
    Source: U.S. Census Bureau cb_<year>_us_<layer>_500k, public domain, loaded by
    `python -m ingestion.census.boundaries`. Grain: one row per (layer, geoid). Geometry is
    PostGIS MultiPolygon, SRID 4326. For spatial joins only; not served.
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
