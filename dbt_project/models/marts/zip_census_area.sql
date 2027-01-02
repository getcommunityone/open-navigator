{{ config(
    materialized='table', on_schema_change='fail', tags=['marts', 'places', 'census'], contract={'enforced': true},
    indexes=[{'columns': ['area_geoid']}]
) }}

/*
    The Census areas people live in inside a ZIP code, each with its name (#6098). The block map on /near-home is drawn from it:
    the ZIP as its tracts, then a tract as its blocks.

    GRAIN: one row per ZIP code and area. PK: (zip, area_geoid). The ZIP is the Census Bureau's 2020 ZIP area, made of whole blocks.

    A TRACT is here for every ZIP somebody in it lives in. A BLOCK is here only with 10 or more homes and a street we can name
    (owner, 2026-12-29: "show 10 homes or more if less than 10 homes specify tract"). The map calls any other block by its tract.
    Names are those of int_census__home_area. A block its named streets don't go round (half of its outline is a creek, say) has
    none there, and is "the Census block along" its longest streets here. A tract whose roads and town aren't loaded is its number.

    latitude, longitude: the middle of where the area's people live inside the ZIP, for its label. Empty where we hold no block points.
*/

with people as (
    select b.zcta as zip, left(b.block_geoid, 11) as tract_geoid, sum(b.population) as residents,
           sum(o.latitude * b.population) / nullif(sum(b.population) filter (where o.block_geoid is not null), 0) as latitude,
           sum(o.longitude * b.population) / nullif(sum(b.population) filter (where o.block_geoid is not null), 0) as longitude
    from {{ ref('stg_census__block_2020') }} as b
    left join {{ source('bronze', 'bronze_census_block_outline_2020') }} as o on o.block_geoid = b.block_geoid
    where b.zcta is not null and b.population > 0
    group by 1, 2
),

along as (
    select block_geoid, array_agg(name order by substring(name from '\d+')::bigint nulls last, name) filter (where rank <= 4) as names
    from {{ ref('int_census__block_street_name') }}
    group by block_geoid
),

blocks as (
    select b.zcta as zip, o.block_geoid, o.latitude, o.longitude,
           coalesce(k.area_name, 'the Census block along ' || {{ names_in_words('a.names') }} || {{ home_area_zip('b.zcta') }}) as area_name
    from {{ source('bronze', 'bronze_census_block_outline_2020') }} as o
    join {{ ref('stg_census__block_2020') }} as b on b.block_geoid = o.block_geoid and b.zcta is not null
    join along as a on a.block_geoid = o.block_geoid
    left join {{ ref('int_census__home_area') }} as k on k.area_geoid = o.block_geoid and k.area_kind = 'block'
    where o.housing_units >= 10
),

areas as (
    select p.zip, p.tract_geoid as area_geoid, 'tract' as area_kind, p.tract_geoid,
           coalesce(k.area_name, {{ home_area_name('p.tract_geoid') }}) as area_name, p.latitude, p.longitude
    from people as p
    left join {{ ref('int_census__home_area') }} as k on k.area_geoid = p.tract_geoid and k.area_kind = 'tract'
    union all
    select zip, block_geoid, 'block', left(block_geoid, 11), area_name, latitude, longitude
    from blocks
)

select
    a.zip::text         as zip,
    a.area_geoid::text  as area_geoid,
    a.area_kind::text   as area_kind,
    a.tract_geoid::text as tract_geoid,
    a.area_name::text   as area_name,
    s.code::text        as state_code,
    {{ state_code_to_name('s.code') }}::text as state,
    a.latitude::double precision  as latitude,
    a.longitude::double precision as longitude
from areas as a
cross join lateral (select {{ state_fips_to_code('left(a.tract_geoid, 2)') }} as code) as s
