{{ config(materialized='table') }}
/*
    Which government governs each place that has none of its own (#2753).

    Grain: one row per jurisdiction in int_jurisdictions whose Census FUNCSTAT is not A/B/C
    (census-designated places, inactive places; statistical or non-functioning county
    subdivisions), plus one row per consolidated county that has a balance place (#2777).
    Places that are governments get no row.

    Rule:
      * A place (municipality) goes to the active town or township (county subdivision, FUNCSTAT
        A/B/C) that holds at least half of its area. That is the local government in New England,
        New York, New Jersey, Pennsylvania, the Midwest township states and others.
      * Otherwise it goes to the active county that holds most of its area (Arlington, VA ->
        Arlington County; the Nashville balance -> Davidson County).
      * A county subdivision with no government goes to its county: the first five digits of its
        10-digit GEOID are the county's GEOID.
      * Merged city-counties (#2777): a "balance" place (FUNCSTAT F) whose county is consolidated
        (FUNCSTAT C) is the government's home, the record people search (Nashville, Louisville,
        Indianapolis). It gets no row of its own; the county points to it with
        governing_basis = 'consolidated_city', and jurisdictions marks it is_government.
      * No row target when neither exists (Alaska's unorganized borough): governing_jurisdiction_id
        is null there.
      * Counties with no government (#2763; FUNCSTAT not A/B/C and not a reviewed override): the active
        city or town with the same area governs (governing_basis = 'same_area_city'): Virginia's
        independent cities, whose county-equivalent (FUNCSTAT F) duplicates the city record
        (manassas_51683 -> manassas_5148952), and Nantucket County -> the Town of Nantucket. "Same
        area" means each covers at least 90% of the other. Otherwise the county is governed by its
        towns and the state (Massachusetts' abolished counties, Connecticut's counties):
        governing_jurisdiction_id is null and governing_basis = 'none'.
      * Reviewed governments that Census doesn't mark active (seed jurisdiction_government_override,
        #2763: the District of Columbia) count as governing bodies, so Washington, DC's place points
        to the District.

    Areas come from Census 1:500k cartographic boundaries (stg_census_boundary, layers place,
    cousub and county). Areas are in degrees squared: only the ratio within one place is used,
    so the projection doesn't matter.
*/

-- Not materialized: kept as separate steps, Postgres guesses 92 places where there are thousands and compares row by row
-- (over 20 minutes; 1 minute inlined, same rows, 2026-12-15).
with j as not materialized (
    select jurisdiction_id, geoid, jurisdiction_type, funcstat
    from {{ ref('int_jurisdictions') }}
),

gov as not materialized (
    select jurisdiction_id, geoid, jurisdiction_type
    from j
    where funcstat in ('A', 'B', 'C')
       -- #2763: reviewed governments Census doesn't mark active (the District of Columbia)
       or jurisdiction_id in (select jurisdiction_id from {{ ref('jurisdiction_government_override') }})
),

nongov_place as (
    select j.jurisdiction_id, j.geoid, b.geom, st_area(b.geom) as place_area
    from j
    inner join {{ ref('stg_census_boundary') }} as b on b.layer = 'place' and b.geoid = j.geoid
    where j.jurisdiction_type = 'municipality' and coalesce(j.funcstat, '') not in ('A', 'B', 'C')
      and j.jurisdiction_id not in (select jurisdiction_id from {{ ref('jurisdiction_government_override') }})
),

town_overlap as (
    select distinct on (p.jurisdiction_id)
        p.jurisdiction_id,
        g.jurisdiction_id as town_jurisdiction_id,
        st_area(st_intersection(p.geom, c.geom)) / nullif(p.place_area, 0) as town_share
    from nongov_place as p
    inner join {{ ref('stg_census_boundary') }} as c
        on c.layer = 'cousub' and c.state_fips = left(p.geoid, 2) and st_intersects(p.geom, c.geom)
    inner join gov as g on g.geoid = c.geoid and g.jurisdiction_type = 'township'
    order by p.jurisdiction_id, st_area(st_intersection(p.geom, c.geom)) desc, g.jurisdiction_id
),

county_overlap as (
    select distinct on (p.jurisdiction_id)
        p.jurisdiction_id,
        g.jurisdiction_id as county_jurisdiction_id
    from nongov_place as p
    inner join {{ ref('stg_census_boundary') }} as c
        on c.layer = 'county' and c.state_fips = left(p.geoid, 2) and st_intersects(p.geom, c.geom)
    inner join gov as g on g.geoid = c.geoid and g.jurisdiction_type = 'county'
    order by p.jurisdiction_id, st_area(st_intersection(p.geom, c.geom)) desc, g.jurisdiction_id
),

-- #2777: balance places of consolidated counties are the government's home, not governed by it.
balance_home as (
    select p.jurisdiction_id as balance_jurisdiction_id, c.county_jurisdiction_id
    from nongov_place as p
    inner join j as pj on pj.jurisdiction_id = p.jurisdiction_id and pj.funcstat = 'F'
    inner join county_overlap as c on c.jurisdiction_id = p.jurisdiction_id
    inner join j as cj on cj.jurisdiction_id = c.county_jurisdiction_id and cj.funcstat = 'C'
),

places as (
    select
        p.jurisdiction_id,
        case when t.town_share >= 0.5 then t.town_jurisdiction_id else c.county_jurisdiction_id end
            as governing_jurisdiction_id,
        case
            when t.town_share >= 0.5 then 'town_or_township'
            when c.county_jurisdiction_id is not null then 'county'
        end as governing_basis,
        c.county_jurisdiction_id
    from nongov_place as p
    left join town_overlap as t on t.jurisdiction_id = p.jurisdiction_id
    left join county_overlap as c on c.jurisdiction_id = p.jurisdiction_id
    where p.jurisdiction_id not in (select balance_jurisdiction_id from balance_home)
),

consolidated_counties as (
    select
        county_jurisdiction_id as jurisdiction_id,
        balance_jurisdiction_id as governing_jurisdiction_id,
        'consolidated_city' as governing_basis,
        county_jurisdiction_id
    from balance_home
),

subdivisions as (
    select distinct on (s.jurisdiction_id)
        s.jurisdiction_id,
        g.jurisdiction_id as governing_jurisdiction_id,
        case when g.jurisdiction_id is not null then 'county' end as governing_basis,
        g.jurisdiction_id as county_jurisdiction_id
    from j as s
    left join gov as g on g.jurisdiction_type = 'county' and g.geoid = left(s.geoid, 5)
    where s.jurisdiction_type = 'township'
      and coalesce(s.funcstat, '') not in ('A', 'B', 'C')
      and length(s.geoid) = 10
    order by s.jurisdiction_id, g.jurisdiction_id
),

all_rows as (
    select
        jurisdiction_id,
        governing_jurisdiction_id::text as governing_jurisdiction_id,
        governing_basis::text as governing_basis,
        county_jurisdiction_id::text as county_jurisdiction_id
    from places
    union all
    select jurisdiction_id, governing_jurisdiction_id::text, governing_basis::text, county_jurisdiction_id::text
    from subdivisions
    union all
    select jurisdiction_id, governing_jurisdiction_id::text, governing_basis::text, county_jurisdiction_id::text
    from consolidated_counties
),

-- #2763: counties with no government of their own.
nongov_county as (
    select j.jurisdiction_id, j.geoid, b.geom, st_area(b.geom) as county_area
    from j
    inner join {{ ref('stg_census_boundary') }} as b on b.layer = 'county' and b.geoid = j.geoid
    -- A county with no FUNCSTAT is left out: unknown is not "no government".
    where j.jurisdiction_type = 'county' and j.funcstat is not null and j.funcstat not in ('A', 'B', 'C')
      and j.jurisdiction_id not in (select jurisdiction_id from {{ ref('jurisdiction_government_override') }})
),

-- The active city (place layer) or town (county subdivision layer) covering the same area: each holds at least
-- 90% of the other. Ties go to the larger overlap, then the city record over the town.
same_area as (
    select distinct on (c.jurisdiction_id)
        c.jurisdiction_id,
        g.jurisdiction_id as city_jurisdiction_id
    from nongov_county as c
    inner join {{ ref('stg_census_boundary') }} as b
        on b.layer in ('place', 'cousub') and b.state_fips = left(c.geoid, 2) and st_intersects(c.geom, b.geom)
    inner join gov as g
        on g.geoid = b.geoid
       and ((b.layer = 'place' and g.jurisdiction_type = 'municipality')
            or (b.layer = 'cousub' and g.jurisdiction_type = 'township'))
    where st_area(st_intersection(c.geom, b.geom)) >= 0.9 * c.county_area
      and st_area(st_intersection(c.geom, b.geom)) >= 0.9 * st_area(b.geom)
    order by c.jurisdiction_id, st_area(st_intersection(c.geom, b.geom)) desc,
        case b.layer when 'place' then 0 else 1 end, g.jurisdiction_id
),

counties as (
    select
        c.jurisdiction_id,
        s.city_jurisdiction_id as governing_jurisdiction_id,
        case when s.city_jurisdiction_id is not null then 'same_area_city' else 'none' end as governing_basis,
        null::text as county_jurisdiction_id
    from nongov_county as c
    left join same_area as s on s.jurisdiction_id = c.jurisdiction_id
),

-- A place whose governing county is a merged city-county points to the city record instead (#2777).
resolved as (
    select
        a.jurisdiction_id,
        case when a.governing_basis = 'county' and bh.balance_jurisdiction_id is not null
             then bh.balance_jurisdiction_id else a.governing_jurisdiction_id end as governing_jurisdiction_id,
        case when a.governing_basis = 'county' and bh.balance_jurisdiction_id is not null
             then 'consolidated_city' else a.governing_basis end as governing_basis,
        a.county_jurisdiction_id
    from all_rows as a
    left join balance_home as bh on bh.county_jurisdiction_id = a.governing_jurisdiction_id

    union all

    select jurisdiction_id, governing_jurisdiction_id::text, governing_basis::text, county_jurisdiction_id
    from counties
)

select jurisdiction_id, governing_jurisdiction_id, governing_basis, county_jurisdiction_id
from resolved
