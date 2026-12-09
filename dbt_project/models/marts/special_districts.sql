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

-- #2874: the latest full-time staff count each district reported to the Census employment survey (ASPEP total,
-- function code 000). ASPEP samples districts outside census years, so a null means "not surveyed", not "no staff".
staff as (
    select distinct on (unit_id) unit_id, full_time_employees, survey_year
    from {{ ref('stg_aspep__employment') }}
    where function_code = '000'
    order by unit_id, survey_year desc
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
    -- #2934: readable names: drop the Census "(City Of) " style prefix, keep small words lower case.
    replace(replace(replace(replace(replace(replace(replace(replace(initcap(regexp_replace(d.unit_name, '^\([^)]*\)\s*', '')), ' And ', ' and '), ' Of ', ' of '), ' The ', ' the '), ' For ', ' for '), ' In ', ' in '), ' On ', ' on '), ' At ', ' at '), ' To ', ' to ')::varchar
                                                                       as name,
    d.unit_name::varchar                                               as census_name,
    d.function_code::varchar                                           as district_function_code,
    -- #2934: sentence case ("Housing and community development").
    (upper(left(d.function_label, 1)) || lower(substr(d.function_label, 2)))::varchar
                                                                       as district_function,
    coalesce(s.state_code, d.state_code)::varchar                      as state_code,
    s.state_name::varchar                                              as state_name,
    c.jurisdiction_id::varchar                                         as county_jurisdiction_id,
    coalesce(c.name, initcap(d.county_area_name))::varchar             as county_name,
    initcap(d.city)::varchar                                           as mailing_city,
    d.website_url::varchar                                             as website_url,
    -- #2874 "the ones that matter": a district we track for meetings, decisions and boards has its own website (the
    -- way to find them) and a function residents deal with. Left out: cemeteries, mortgage credit, industrial
    -- development, miscellaneous commercial, parking, corrections and reclamation. Decision page:
    -- web_docs/docs/development/special-districts-tracking.md.
    (d.website_url is not null
        and coalesce(d.function_code, '') not in ('02', '03', '04', '05', '41', '42', '60', '86'))::boolean
                                                                       as is_tracked,
    st.full_time_employees::integer                                    as full_time_employees,
    st.survey_year::integer                                            as employees_survey_year,
    d.source_year::integer                                             as source_year,
    d.source_updated_at::timestamp                                     as source_updated_at
from districts d
left join counties c on c.geoid = d.county_fips
left join states s on s.fips_state = d.fips_state
left join staff st on st.unit_id = d.census_gov_id
