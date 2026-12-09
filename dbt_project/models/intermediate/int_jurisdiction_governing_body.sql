{{ config(materialized='table') }}
/*
    Which government governs each place that has none of its own (#2753).

    Grain: one row per jurisdiction in int_jurisdictions whose Census FUNCSTAT is not A/B/C
    (census-designated places, consolidated-city balances, inactive places; statistical or
    non-functioning county subdivisions). Places that are governments get no row.

    Rule:
      * A place (municipality) goes to the active town or township (county subdivision, FUNCSTAT
        A/B/C) that holds at least half of its area. That is the local government in New England,
        New York, New Jersey, Pennsylvania, the Midwest township states and others.
      * Otherwise it goes to the active county that holds most of its area (Arlington, VA ->
        Arlington County; the Nashville balance -> Davidson County).
      * A county subdivision with no government goes to its county: the first five digits of its
        10-digit GEOID are the county's GEOID.
      * No row target when neither exists (Alaska's unorganized borough, DC): governing_jurisdiction_id
        is null there.

    Areas come from Census 1:500k cartographic boundaries (stg_census_boundary, layers place,
    cousub and county). Areas are in degrees squared: only the ratio within one place is used,
    so the projection doesn't matter.
*/

with j as (
    select jurisdiction_id, geoid, jurisdiction_type, funcstat
    from {{ ref('int_jurisdictions') }}
),

gov as (
    select jurisdiction_id, geoid, jurisdiction_type
    from j
    where funcstat in ('A', 'B', 'C')
),

nongov_place as (
    select j.jurisdiction_id, j.geoid, b.geom, st_area(b.geom) as place_area
    from j
    inner join {{ ref('stg_census_boundary') }} as b on b.layer = 'place' and b.geoid = j.geoid
    where j.jurisdiction_type = 'municipality' and coalesce(j.funcstat, '') not in ('A', 'B', 'C')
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
)

select
    jurisdiction_id,
    governing_jurisdiction_id::text as governing_jurisdiction_id,
    governing_basis::text as governing_basis,
    county_jurisdiction_id::text as county_jurisdiction_id
from places
union all
select
    jurisdiction_id,
    governing_jurisdiction_id::text,
    governing_basis::text,
    county_jurisdiction_id::text
from subdivisions
