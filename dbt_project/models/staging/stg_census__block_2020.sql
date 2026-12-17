{{ config(materialized='view') }}

/*
    Staging: Census 2020 blocks (#2927). One row per block. Codes become the geoids our jurisdictions use:
    county = state+county (5), place = state+place (7), township = state+county+county subdivision (10),
    school district = state+district (7). Unified school district first, else elementary.
*/

select
    block_geoid::text                                                        as block_geoid,
    state_fips::text                                                         as state_fips,
    (state_fips || county_fips)::text                                        as county_geoid,
    nullif(zcta, '')::text                                                   as zcta,
    case when nullif(place_fips, '') is not null then state_fips || place_fips end::text
                                                                             as place_geoid,
    case when nullif(cousub_fips, '') is not null then state_fips || county_fips || cousub_fips end::text
                                                                             as township_geoid,
    case when coalesce(nullif(sd_unified, ''), nullif(sd_elementary, '')) is not null
         then state_fips || coalesce(nullif(sd_unified, ''), nullif(sd_elementary, '')) end::text
                                                                             as school_district_geoid,
    coalesce(population, 0)::integer                                         as population,
    source_year::integer                                                     as source_year
from {{ source('bronze', 'bronze_census_block_2020') }}
