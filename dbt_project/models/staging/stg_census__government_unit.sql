{{ config(materialized='view') }}

/*
    Staging: Census 2022 Government Units (#2871, #2872). One row per government (census_gov_id).
    Types pinned here; codes split from their labels ("24 - LOCAL FIRE PROTECTION" -> '24', 'Local Fire Protection').

    website_url: the Census WEB_ADDRESS with a scheme added when missing, kept only when it looks like the unit's
    own site. Dropped: social and directory sites, and any URL listed for 3 or more units (a management company,
    state association or federal page shared by many districts, e.g. one firm's site on 64 districts).
*/

with src as (
    select
        census_gov_id::text                                              as census_gov_id,
        sheet::text                                                      as sheet,
        nullif(census_pid6, '')::text                                    as census_pid6,
        unit_name::text                                                  as unit_name,
        nullif(split_part(unit_type, ' - ', 1), '')::text                as unit_type_code,
        nullif(split_part(function_name, ' - ', 1), '')::text            as function_code,
        initcap(nullif(trim(substr(function_name, strpos(function_name, ' - ') + 3)), ''))::text
                                                                         as function_label,
        contact_title::text                                              as contact_title,
        city::text                                                       as city,
        upper(state_code)::text                                          as state_code,
        zip::text                                                        as zip,
        case
            when web_address is null or web_address ~ '\s' then null
            when web_address ~* '^https?://' then rtrim(web_address, '/')
            else 'http://' || rtrim(lower(web_address), '/')
        end                                                              as web_url,
        nullif(regexp_replace(population, '\.0+$', ''), '')::bigint      as population,
        nullif(regexp_replace(enrollment, '\.0+$', ''), '')::bigint      as enrollment,
        fips_state::text                                                 as fips_state,
        fips_county::text                                                as fips_county,
        fips_place::text                                                 as fips_place,
        (fips_state || fips_county)::text                                as county_fips,
        county_area_name::text                                           as county_area_name,
        is_active::boolean                                               as is_active,
        source_year::integer                                             as source_year,
        ingested_at::timestamp                                           as source_updated_at
    from {{ source('bronze', 'bronze_census_government_unit') }}
),

keyed as (
    select
        *,
        regexp_replace(regexp_replace(lower(web_url), '^https?://(www\.)?', ''), '/+$', '') as url_key
    from src
)

select
    census_gov_id, sheet, census_pid6, unit_name, unit_type_code, function_code, function_label, contact_title,
    city, state_code, zip,
    case
        when web_url is null then null
        when url_key !~ '^[a-z0-9-]+(\.[a-z0-9-]+)+(/|$)' then null
        when url_key ~ '^(facebook|twitter|x|instagram|linkedin|youtube|whitepages|yelp|mapquest|nextdoor)\.com'
          or url_key ~ '(^|\.)archive\.org' then null
        when count(*) over (partition by url_key) >= 3 then null
        else web_url
    end                                                                  as website_url,
    web_url                                                              as web_address_raw,
    population, enrollment, fips_state, fips_county, fips_place, county_fips, county_area_name,
    is_active, source_year, source_updated_at
from keyed
