{{
  config(
    materialized='table',
    tags=['marts', 'schools', 'serving'],
    indexes=[
      {'columns': ['jurisdiction_id'], 'type': 'btree'},
      {'columns': ['county_jurisdiction_id'], 'type': 'btree'},
      {'columns': ['school_district_jurisdiction_id'], 'type': 'btree'},
      {'columns': ['lower(name collate "C") gin_trgm_ops'], 'type': 'gin'}
    ]
  )
}}

/*
    Mart: public_school (#4221; coordinates come with #4222): one row per open public school in the NCES Common Core of
    Data directory. Schools that are closed, inactive or not open yet are left out.

    PK  ncessch.
    FK  jurisdiction_id -> jurisdictions: the city or town in the school's street address, matched by name within its state.
        A postal city can reach past the city limits, so this is "by address", and the page says so.
    FK  school_district_jurisdiction_id -> jurisdictions, by the district's NCES id; null for a charter or other operator
        that has no district page.
    FK  county_jurisdiction_id -> jurisdictions: the town's county when it has only one, else the county holding most of the
        district's land.

    latitude, longitude (#4222): the school's point from the NCES EDGE public school geocodes for the same school year,
    null when the geocode file has no row for the school.

    The index on the name in small letters is for GET /api/lookup/school (#5832), which writes it the same way.

    The directory is about buildings and offices. No student data is read or kept.
*/

with town as (
    select distinct on (state_code, lower(name))
        state_code, lower(name) as town_key, jurisdiction_id
    from {{ ref('jurisdictions') }}
    where jurisdiction_type in ('city', 'town') and is_government
    order by state_code, lower(name), jurisdiction_type, jurisdiction_id
),

district as (
    select distinct on (geoid) geoid, jurisdiction_id
    from {{ ref('jurisdictions') }}
    where jurisdiction_type = 'school_district' and geoid is not null
    order by geoid, jurisdiction_id
),

only_county as (
    select jurisdiction_id, min(county_jurisdiction_id) as county_jurisdiction_id
    from {{ ref('place_county') }}
    group by 1
    having count(*) = 1
),

main_county as (
    select distinct on (jurisdiction_id) jurisdiction_id, county_jurisdiction_id
    from {{ ref('place_county') }}
    order by jurisdiction_id, land_share desc nulls last, county_jurisdiction_id
),

geocode as (
    select distinct on (ncessch)
        ncessch,
        nullif(trim(lat), '')::double precision as latitude,
        nullif(trim(lon), '')::double precision as longitude
    from {{ source('bronze', 'bronze_nces_school_geocode') }}
    where nullif(trim(lat), '') is not null and nullif(trim(lon), '') is not null
    order by ncessch, schoolyear desc
),

school as (
    select
        *,
        upper(trim(coalesce(location_state, state_code))) as st
    from {{ source('bronze', 'bronze_schools_nces') }}
    where status in ('Open', 'New', 'Reopened', 'Added', 'Changed Boundary/Agency')
      and nullif(trim(name), '') is not null
      and upper(trim(coalesce(location_state, state_code))) ~ '^[A-Z]{2}$'
)

select
    s.ncessch::text                                              as ncessch,
    trim(s.name)::text                                           as name,
    s.school_type::text                                          as school_type,
    (s.charter = 'Yes')::boolean                                 as is_charter,
    s.leaid::text                                                as nces_district_id,
    nullif(trim(s.lea_name), '')::text                           as district_name,
    d.jurisdiction_id::text                                      as school_district_jurisdiction_id,
    t.jurisdiction_id::text                                      as jurisdiction_id,
    coalesce(oc.county_jurisdiction_id, mc.county_jurisdiction_id)::text as county_jurisdiction_id,
    nullif(trim(concat_ws(', ', nullif(trim(s.address), ''), nullif(trim(s.address2), ''))), '')::text as address,
    nullif(trim(s.city), '')::text                               as city,
    {{ zip5('s.zip') }}::text                                    as zip,
    s.st::text                                                   as state_code,
    ({{ state_code_to_name('s.st') }})::text                     as state,
    nullif(trim(s.phone), '')::text                              as phone,
    case
        when trim(s.website) ~* '^https?://' then trim(s.website)
        when trim(s.website) ~* '^[a-z0-9.-]+\.[a-z]{2,}' then 'http://' || trim(s.website)
    end::text                                                    as website_url,
    g.latitude::double precision                                 as latitude,
    g.longitude::double precision                                as longitude,
    substring(s.school_year from '^([0-9]{4})')::integer         as school_year_start,
    s.loaded_at::timestamptz                                     as fetched_at
from school as s
left join town as t on t.state_code = s.st and t.town_key = lower(trim(s.city))
left join district as d on d.geoid = s.leaid
left join geocode as g on g.ncessch = s.ncessch
left join only_county as oc on oc.jurisdiction_id = t.jurisdiction_id
left join main_county as mc on mc.jurisdiction_id = d.jurisdiction_id
