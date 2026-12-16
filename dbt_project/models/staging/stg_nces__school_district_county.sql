{{ config(materialized='view') }}

/*
    Staging: NCES EDGE school district to county relationship file (#3513). One row per (district_geoid, county_geoid).

    land_share is the district's land in this county / all its land, 0 to 1; null when the file gives no land area.
    A part with no land at all (water only) is dropped unless it is the district's only part, so a lake doesn't add a
    county to a district's roll-ups. vintage_year is cast to integer here (CLAUDE.md, Calendar years).
*/

with source as (
    select
        trim(district_geoid)::text                     as district_geoid,
        trim(county_geoid)::text                       as county_geoid,
        land_area_m2::bigint                           as land_area_m2,
        district_land_area_m2::bigint                  as district_land_area_m2,
        nullif(substring(vintage_year from '[0-9]{4}'), '')::integer as vintage_year,
        source_url::text                               as source_url
    from {{ source('bronze', 'bronze_nces_school_district_county') }}
    where district_geoid ~ '^[0-9]{7}$' and county_geoid ~ '^[0-9]{5}$'
),

parts as (
    select
        *,
        count(*) over (partition by district_geoid) as part_count
    from source
)

select
    district_geoid,
    county_geoid,
    land_area_m2,
    district_land_area_m2,
    round(least(greatest(land_area_m2::numeric / nullif(district_land_area_m2, 0), 0), 1), 4) as land_share,
    vintage_year,
    source_url
from parts
where part_count = 1 or land_area_m2 is null or land_area_m2 > 0
