{{ config(materialized='view') }}

/*
    Staging: the inside point of each Census 2020 block (#2928), as a point in the CRS the district boundaries use.
    One row per block, only for the states with loaded district boundaries (ingestion.census.block_points).
*/

select
    block_geoid::text                                                       as block_geoid,
    state_code::varchar                                                     as state_code,
    ST_SetSRID(ST_MakePoint(longitude, latitude), 4269)::geometry(Point, 4269) as geom
from {{ source('bronze', 'bronze_census_block_point_2020') }}
