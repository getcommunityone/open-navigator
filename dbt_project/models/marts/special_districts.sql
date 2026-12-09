{{
  config(
    materialized='table',
    tags=['gold', 'jurisdictions', 'special_districts'],
    indexes=[
      {'columns': ['jurisdiction_id'], 'unique': True},
      {'columns': ['state_code'], 'type': 'btree'},
      {'columns': ['county_jurisdiction_id'], 'type': 'btree'},
      {'columns': ['district_function_code'], 'type': 'btree'}
    ]
  )
}}

/*
#2872 (epic #2870): every active special district in the Census 2022 Government Units list (fire, water, sewer,
housing, libraries, parks, transit, hospital, soil and water conservation and others).

Grain: one row per district. PK jurisdiction_id = 'special_district_' || census_gov_id, the id the district will
keep when it joins jurisdictions (#2880). county_jurisdiction_id is the county of the district's mailing address
(Census FIPS), not its full service area, which can cross county lines.
*/

with districts as (
    select *
    from {{ ref('stg_census__government_unit') }}
    where sheet = 'special_district'
      and is_active
),

counties as (
    select jurisdiction_id, geoid, name
    from {{ ref('jurisdictions') }}
    where jurisdiction_category = 'county'
),

-- The state comes from the Census state FIPS code; some rows have no mailing state.
states as (
    select geoid as fips_state, max(state_code) as state_code, max(name) as state_name
    from {{ ref('jurisdictions') }}
    where jurisdiction_type = 'state'
    group by geoid
)

select
    ('special_district_' || d.census_gov_id)::varchar                  as jurisdiction_id,
    d.census_gov_id::varchar                                           as census_gov_id,
    initcap(d.unit_name)::varchar                                      as name,
    d.unit_name::varchar                                               as census_name,
    d.function_code::varchar                                           as district_function_code,
    d.function_label::varchar                                          as district_function,
    coalesce(s.state_code, d.state_code)::varchar                      as state_code,
    s.state_name::varchar                                              as state_name,
    c.jurisdiction_id::varchar                                         as county_jurisdiction_id,
    coalesce(c.name, initcap(d.county_area_name))::varchar             as county_name,
    initcap(d.city)::varchar                                           as mailing_city,
    d.website_url::varchar                                             as website_url,
    d.source_year::integer                                             as source_year,
    d.source_updated_at::timestamp                                     as source_updated_at
from districts d
left join counties c on c.geoid = d.county_fips
left join states s on s.fips_state = d.fips_state
