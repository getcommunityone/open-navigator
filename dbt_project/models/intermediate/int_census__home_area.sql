{{
    config(
        materialized='table',
        tags=['intermediate', 'census', 'geocode'],
        pre_hook=[
            "create table if not exists bronze.bronze_census_block_outline_2020 (block_geoid text primary key, housing_units integer, outline_meters double precision not null, latitude double precision not null, longitude double precision not null, loaded_at timestamptz not null default now())",
            "create table if not exists bronze.bronze_census_block_street_2020 (block_geoid text not null, street_name text not null, road_class text not null, meters double precision not null, primary key (block_geoid, street_name))",
            "create table if not exists bronze.bronze_census_tract_road_2020 (tract_geoid text not null, road_name text not null, road_class text not null, meters double precision not null, primary key (tract_geoid, road_name))"
        ]
    )
}}

/*
    int_census__home_area (#5636): what a private home's Census area is called, in place of its address.

    GRAIN: one row per area a home may be shown by. PK area_geoid: a 15-digit block or an 11-digit tract.

    Owner's rule, 2026-12-29: "show 10 homes or more if less than 10 homes specify tract".

    A BLOCK is here only when it has 10 or more housing units (2020 count) and streets we can name go round it: at least two of
    them, on at least half of its outline. Up to four are named, the longest first chosen. A street that touches less than 5% of the
    outline is left out. Creeks, rail lines and unnamed roads count in the outline and are never named.

    A TRACT is the part of town it is in and up to two main roads (primary or secondary) in or beside it. The town is the city
    or Census-listed community where at least half of its people live, else such a township or New England town, else the county.
    The part of town compares the middle of where the tract's people live with the town's own point: "central" within about a
    third of the town's radius, else the compass direction. When nearly the whole town is in the tract, it is "the Springfield area".

    Both end with their ZIP Code (owner, 2026-12-30): "(ZIP 35401)". It is the Census Bureau's 2020 ZIP area, which is made of whole
    blocks, so it narrows neither area down. A tract has the ZIP where more than half of its people live, and none when there is no such ZIP.
*/

with blocks as materialized (
    select o.block_geoid, left(o.block_geoid, 11) as tract_geoid, o.housing_units, o.outline_meters, o.latitude, o.longitude,
           b.population, b.state_fips, b.county_fips, b.place_fips, b.cousub_fips, b.zcta
    from {{ source('bronze', 'bronze_census_block_outline_2020') }} as o
    left join {{ source('bronze', 'bronze_census_block_2020') }} as b on b.block_geoid = o.block_geoid
),

-- ---- blocks ----
streets as (
    select s.block_geoid, {{ street_base_name('n.name') }} as base_name, s.meters / b.outline_meters as share, n.name
    from {{ source('bronze', 'bronze_census_block_street_2020') }} as s
    join blocks as b on b.block_geoid = s.block_geoid and b.housing_units >= 10
    cross join lateral (select regexp_replace(s.street_name, '^(I|US|CR|SR)- ', '\1-') as name) as n
    where s.road_class in ('S1100', 'S1200', 'S1400') and n.name ~ '[A-Za-z]{2}|^I-\d' and n.name !~* '\m(alley|aly|driveway|drwy)\M'
),

block_streets as (
    select block_geoid, {{ street_shown_name('name', 'base_name', 'share') }} as name, sum(share) as share,
           row_number() over (partition by block_geoid order by sum(share) desc, base_name) as rank
    from streets
    group by block_geoid, base_name
    having sum(share) >= 0.05
),

named_blocks as (
    select block_geoid,
           array_agg(name order by substring(name from '\d+')::bigint nulls last, name) filter (where rank <= 4) as names
    from block_streets
    group by block_geoid
    having count(*) >= 2 and sum(share) >= 0.5
),

-- ---- tracts ----
people as (
    select tract_geoid, state_fips, county_fips, place_fips, cousub_fips, sum(coalesce(population, 0)) as population
    from blocks
    group by 1, 2, 3, 4, 5
),

middles as (
    select tract_geoid, sum(population) as population,
           sum(latitude * weight) / sum(weight) as latitude, sum(longitude * weight) / sum(weight) as longitude
    from (select *, coalesce(population, 0) + 0.01 as weight from blocks) as w
    group by tract_geoid
),

towns as (
    select tract_geoid, 1 as rank, state_fips || place_fips as geoid, 'city' as kind, sum(population) as population
    from people where place_fips is not null group by 1, 3
    union all
    select tract_geoid, 2, state_fips || county_fips || cousub_fips, 'town', sum(population)
    from people where cousub_fips is not null group by 1, 3
    union all
    select tract_geoid, 3, left(tract_geoid, 5), 'county', max(population) from middles group by 1
),

town as (
    select distinct on (t.tract_geoid)
        t.tract_geoid, t.kind, j.name, j.latitude::double precision as latitude, j.longitude::double precision as longitude,
        sqrt(nullif(j.area_sq_miles, 0) / pi())::double precision as radius_miles,
        m.latitude as tract_latitude, m.longitude as tract_longitude,
        t.kind <> 'county' and t.population >= 0.8 * nullif(j.population, 0) as holds_the_town
    from towns as t
    join middles as m on m.tract_geoid = t.tract_geoid
    join {{ ref('jurisdictions') }} as j on j.geoid = t.geoid and j.jurisdiction_type = t.kind
    where (t.kind = 'county' or t.population >= 0.5 * nullif(m.population, 0)) and (t.kind <> 'town' or j.is_government)
      and j.latitude is not null and nullif(btrim(j.name), '') is not null
    order by t.tract_geoid, t.rank, j.jurisdiction_id
),

parts as (
    select t.*, d.north, d.east, sqrt(d.north ^ 2 + d.east ^ 2) as miles_away, degrees(atan2(d.east, d.north)) as bearing
    from town as t
    cross join lateral (
        select (t.tract_latitude - t.latitude) * 69.0 as north, (t.tract_longitude - t.longitude) * 69.0 * cos(radians(t.latitude)) as east
    ) as d
),

roads as (
    select tract_geoid, {{ street_shown_name('name', 'base_name', 'meters') }} as name,
           row_number() over (partition by tract_geoid order by sum(meters) desc, base_name) as rank
    from (
        select r.tract_geoid, n.name, {{ street_base_name('n.name') }} as base_name, r.meters
        from {{ source('bronze', 'bronze_census_tract_road_2020') }} as r
        cross join lateral (select regexp_replace(r.road_name, '^(I|US|CR|SR)- ', '\1-') as name) as n
        where r.road_class in ('S1100', 'S1200')
    ) as x
    group by tract_geoid, base_name
    having sum(meters) >= 200
),

main_roads as (
    select tract_geoid, array_agg(name order by rank) as names from roads where rank <= 2 group by tract_geoid
),

tract_zip as (
    select z.tract_geoid, z.zcta
    from (select tract_geoid, zcta, sum(population) as population from blocks where zcta is not null group by 1, 2) as z
    join middles as m on m.tract_geoid = z.tract_geoid
    where z.population > 0.5 * nullif(m.population, 0)
)

select
    b.block_geoid::text as area_geoid,
    'block'::text       as area_kind,
    ('the Census block bounded by ' || {{ names_in_words('n.names') }} || {{ home_area_zip('b.zcta') }})::text as area_name,
    b.latitude::double precision  as latitude,
    b.longitude::double precision as longitude
from named_blocks as n
join blocks as b on b.block_geoid = n.block_geoid

union all

select
    p.tract_geoid::text,
    'tract'::text,
    (case when p.holds_the_town then 'the ' || p.name || ' area'
          when p.radius_miles is null or p.miles_away < 0.35 * p.radius_miles then 'central ' || p.name
          else (array['north', 'northeast', 'east', 'southeast', 'south', 'southwest', 'west', 'northwest'])[1 + mod(round((p.bearing + 360) / 45)::int, 8)] || ' ' || p.name
     end || coalesce(' near ' || {{ names_in_words('r.names') }}, '') || {{ home_area_zip('z.zcta') }})::text,
    null::double precision,
    null::double precision
from parts as p
left join main_roads as r on r.tract_geoid = p.tract_geoid
left join tract_zip as z on z.tract_geoid = p.tract_geoid
