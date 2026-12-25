{{
  config(
    materialized='table',
    tags=['intermediate', 'zip_lookup', 'special_districts'],
    indexes=[
      {'columns': ['block_geoid'], 'unique': True},
      {'columns': ['geom'], 'type': 'gist'}
    ]
  )
}}

/*
Census 2020 blocks with residents and a ZIP area, with their inside point (#2928). One row per block_geoid, only for the
states with loaded district boundaries. A table, because the point-in-boundary join needs the spatial index: without it
the join ran past 100 seconds for one state, with it about 10.
*/

select
    b.block_geoid::text                 as block_geoid,
    p.state_code::varchar               as state_code,
    b.zcta::varchar                     as zcta,
    b.population::integer               as population,
    p.geom::geometry(Point, 4269)       as geom
from {{ ref('stg_census__block_2020') }} b
join {{ ref('stg_census__block_point_2020') }} p on p.block_geoid = b.block_geoid
where b.zcta is not null and b.population > 0
