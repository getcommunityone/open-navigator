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
),

main_zip as (
    select distinct on (tract_geoid) tract_geoid, zcta
    from people
    order by tract_geoid, residents desc, zcta
),

-- Connecticut's 2020 tracts are numbered under its old counties; the newer boundaries number the same tracts under its planning
-- regions. A tract number is used once in the state, so the last six digits match the two (#5848).
connecticut as (
    select distinct left(geoid, 11) as tract_geoid
    from {{ source('bronze', 'bronze_census_block_group') }} where state_code = 'CT'
),

tracts as (
    select tract_geoid, zcta from main_zip
    union
    select c.tract_geoid, m.zcta
    from connecticut as c
    join main_zip as m on left(m.tract_geoid, 2) = '09' and right(m.tract_geoid, 6) = right(c.tract_geoid, 6)
    where not exists (select 1 from main_zip as x where x.tract_geoid = c.tract_geoid)
)

select
    t.tract_geoid::text as tract_geoid,
    t.zcta::text        as zip,
    {{ state_fips_to_code('left(t.tract_geoid, 2)') }}::text as state_code
from tracts as t
