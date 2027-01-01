{{
    config(
        materialized='table',
        on_schema_change='fail',
        contract={'enforced': true},
        tags=['marts', 'jurisdictions', 'editions'],
        indexes=[
            {'columns': ['county_jurisdiction_id']},
        ]
    )
}}

/*
    place_county: which counties each local government sits in (#3511), for the weekly edition's county roll-ups
    (weekly-edition-design.md, "Places linked to their counties").

    GRAIN: one row per (jurisdiction_id, county_jurisdiction_id). A place in two counties has two rows and shows in
    both counties' roll-ups. PK: both columns; both FK -> jurisdictions.

    Built from what the warehouse already holds, with no Census relationship file (decision recorded in the design doc,
    2026-12-13), plus the NCES school district to county file for school districts (#3513):
      - town (county subdivision): its 10-digit geoid starts with the 5-digit county geoid
        (North Reading 2501748955 -> Middlesex 25017). relationship_source 'cousub_code', land_share 1: county
        subdivisions nest inside one county.
      - city (Census place): the place polygon overlaid on the county polygons in stg_census_boundary (Census 1:500k
        cartographic boundaries). Every county holding at least 1% of the place's area, and always the largest, so
        a sliver from the generalised outlines doesn't make a second county. land_share is that share of the
        place's area (degrees squared: only the ratio within one place is used, as in
        int_jurisdiction_governing_body). relationship_source 'place_boundary_overlay'.
      - city with no polygon (21 locally): the county from jurisdiction_county_crosswalk.
        relationship_source 'county_fips_enrichment', land_share null.
      - school district: every county the NCES EDGE school district to county relationship file gives it
        (stg_nces__school_district_county, #3513). relationship_source 'nces_relationship_file', land_share the
        district's land in that county from the file. A district that crosses a county line is in each county's
        roll-up.
      - school district the file lacks: the county whose polygon holds the district's point (jurisdictions
        latitude/longitude). relationship_source 'district_point', land_share null, one county.
      - school district with neither (special services districts, county offices of education): the county where most of
        its schools are, from the NCES public school file (bronze_nces_school_geocode, #6006). relationship_source
        'nces_school_file', land_share null, one county.
    Counties and states have no rows.
*/

with county as (
    select jurisdiction_id::text as county_jurisdiction_id, geoid::text as county_geoid
    from {{ ref('jurisdictions') }}
    where jurisdiction_type = 'county'
),

place as (
    select jurisdiction_id::text as jurisdiction_id, geoid::text as geoid, jurisdiction_type::text as jurisdiction_type,
           latitude::float8 as latitude, longitude::float8 as longitude
    from {{ ref('jurisdictions') }}
    where jurisdiction_type in ('town', 'city', 'school_district')
      and geoid is not null
),

town_county as (
    select p.jurisdiction_id, c.county_jurisdiction_id, 'cousub_code'::text as relationship_source,
           1::numeric as land_share
    from place as p
    inner join county as c on c.county_geoid = left(p.geoid, 5)
    where p.jurisdiction_type = 'town' and length(p.geoid) = 10
),

city_overlap as (
    select
        p.jurisdiction_id,
        cb.geoid as county_geoid,
        st_area(st_intersection(pb.geom, cb.geom)) / nullif(st_area(pb.geom), 0) as share
    from place as p
    inner join {{ ref('stg_census_boundary') }} as pb on pb.layer = 'place' and pb.geoid = p.geoid
    inner join {{ ref('stg_census_boundary') }} as cb
        on cb.layer = 'county' and cb.state_fips = pb.state_fips and st_intersects(pb.geom, cb.geom)
    where p.jurisdiction_type = 'city'
),

city_overlap_ranked as (
    select *, row_number() over (partition by jurisdiction_id order by share desc nulls last, county_geoid) as rn
    from city_overlap
),

city_county as (
    select o.jurisdiction_id, c.county_jurisdiction_id, 'place_boundary_overlay'::text as relationship_source,
           round(least(greatest(o.share, 0), 1)::numeric, 4) as land_share
    from city_overlap_ranked as o
    inner join county as c on c.county_geoid = o.county_geoid
    where o.rn = 1 or o.share >= 0.01
),

city_fallback as (
    select p.jurisdiction_id, c.county_jurisdiction_id, 'county_fips_enrichment'::text as relationship_source,
           null::numeric as land_share
    from place as p
    inner join {{ ref('jurisdiction_county_crosswalk') }} as x on x.geoid = p.geoid
    inner join county as c on c.county_geoid = x.county_fips
    where p.jurisdiction_type = 'city'
      and not exists (select 1 from {{ ref('stg_census_boundary') }} as b where b.layer = 'place' and b.geoid = p.geoid)
),

district_file as (
    select p.jurisdiction_id, c.county_jurisdiction_id, 'nces_relationship_file'::text as relationship_source,
           f.land_share
    from place as p
    inner join {{ ref('stg_nces__school_district_county') }} as f on f.district_geoid = p.geoid
    inner join county as c on c.county_geoid = f.county_geoid
    where p.jurisdiction_type = 'school_district'
),

district_county as (
    select distinct on (p.jurisdiction_id)
        p.jurisdiction_id, c.county_jurisdiction_id, 'district_point'::text as relationship_source,
        null::numeric as land_share
    from place as p
    inner join {{ ref('stg_census_boundary') }} as cb
        on cb.layer = 'county' and cb.state_fips = left(p.geoid, 2)
       and st_intersects(cb.geom, st_setsrid(st_makepoint(p.longitude, p.latitude), 4326))
    inner join county as c on c.county_geoid = cb.geoid
    where p.jurisdiction_type = 'school_district'
      and p.latitude is not null and p.longitude is not null
      and not exists (select 1 from district_file as df where df.jurisdiction_id = p.jurisdiction_id)
    order by p.jurisdiction_id, cb.geoid
),

district_school as (
    select distinct on (p.jurisdiction_id)
        p.jurisdiction_id, c.county_jurisdiction_id, 'nces_school_file'::text as relationship_source,
        null::numeric as land_share
    from place as p
    inner join (
        select leaid, cnty, count(distinct ncessch) as schools
        from {{ source('bronze', 'bronze_nces_school_geocode') }}
        group by 1, 2
    ) as s on s.leaid = p.geoid
    inner join county as c on c.county_geoid = s.cnty
    where p.jurisdiction_type = 'school_district'
      and not exists (select 1 from district_file as df where df.jurisdiction_id = p.jurisdiction_id)
      and not exists (select 1 from district_county as dc where dc.jurisdiction_id = p.jurisdiction_id)
    order by p.jurisdiction_id, s.schools desc, s.cnty
),

linked as (
    select * from town_county
    union all select * from city_county
    union all select * from city_fallback
    union all select * from district_file
    union all select * from district_county
    union all select * from district_school
)

select
    jurisdiction_id::text           as jurisdiction_id,
    county_jurisdiction_id::text    as county_jurisdiction_id,
    relationship_source::text       as relationship_source,
    land_share::numeric(6, 4)       as land_share
from linked
