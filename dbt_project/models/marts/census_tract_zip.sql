{{ config(
    materialized='table', on_schema_change='fail', tags=['marts', 'places', 'reels'], contract={'enforced': true}
) }}

/*
    The ZIP area most residents of a 2020 Census tract live in (#5841), so a reader's neighborhood can be widened to its ZIP.
    GRAIN: one row per tract with residents and a ZIP area. PK: tract_geoid. A tie goes to the lower ZIP.
*/

with people as (
    select left(block_geoid, 11) as tract_geoid, zcta, sum(population) as residents
    from {{ ref('stg_census__block_2020') }}
    where zcta is not null and population > 0
    group by 1, 2
)

select distinct on (p.tract_geoid)
    p.tract_geoid::text as tract_geoid,
    p.zcta::text        as zip,
    {{ state_fips_to_code('left(p.tract_geoid, 2)') }}::text as state_code
from people as p
order by p.tract_geoid, p.residents desc, p.zcta
