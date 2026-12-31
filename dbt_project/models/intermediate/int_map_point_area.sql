{{ config(
    materialized='table', tags=['intermediate', 'places'],
    indexes=[{'columns': ['record_id'], 'unique': true}],
    post_hook="analyze {{ this }}",
) }}

/*
    The Census block group, city and county subdivision each point of int_map_point is in (#5847, #5848).
    Grain: one row per record_id inside a U.S. block group. A point on a line between two areas goes to the first by code.

    Each area is read once and takes the points inside it. `offset 0` keeps the planner to that order: point by point, 5 million
    points took hours (measured 31 December 2026: 1,000 points in 1.5 to 2.5 seconds; area by area, all of them in 2 minutes).
*/

with in_group as (
    select distinct on (x.record_id) x.record_id, b.geoid, b.state_code
    from {{ source('bronze', 'bronze_census_block_group') }} as b
    cross join lateral (select p.record_id from {{ ref('int_map_point') }} as p where st_intersects(b.geom, p.geom) offset 0) as x
    order by x.record_id, b.vintage desc, b.geoid
),

in_place as (
    select x.record_id, min(b.geoid) as geoid
    from {{ ref('stg_census_boundary') }} as b
    cross join lateral (select p.record_id from {{ ref('int_map_point') }} as p where st_intersects(b.geom, p.geom) offset 0) as x
    where b.layer = 'place'
    group by x.record_id
),

in_town as (
    select x.record_id, min(b.geoid) as geoid
    from {{ ref('stg_census_boundary') }} as b
    cross join lateral (select p.record_id from {{ ref('int_map_point') }} as p where st_intersects(b.geom, p.geom) offset 0) as x
    where b.layer = 'cousub'
    group by x.record_id
)

select
    g.record_id::text   as record_id,
    g.geoid::text       as block_group_geoid,
    g.state_code::text  as state_code,
    pl.geoid::text      as place_geoid,
    tw.geoid::text      as town_geoid
from in_group as g
left join in_place as pl on pl.record_id = g.record_id
left join in_town as tw on tw.record_id = g.record_id
