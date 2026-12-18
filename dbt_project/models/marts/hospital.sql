{{ config(materialized='table', tags=['marts', 'hospital']) }}

/*
    hospital (#2623): every Medicare-certified hospital in CMS Care Compare's Hospital General Information file.
    One row per hospital (PK ccn, its CMS certification number).

    - care_location_id (FK -> care_location): the Care Locations layer's hospital point (#3128), matched as
      hospital_ed_time matches it: same state and 5-digit ZIP, and the same normalized street address or name, only
      when exactly one point matches. Otherwise null, never guessed.
    - jurisdiction_id (FK -> jurisdictions): the county. From the matched point's county (the Census boundary that
      contains it) when there is one; otherwise the county holding most of the ZIP code's residents (HUD ZIP-county
      crosswalk). county_from says which. Null when neither gives a county in jurisdictions.
    - The CMS star rating stays in bronze and isn't served.
*/

with h as (
    select * from {{ ref('stg_cms__hospital_general') }}
),

hospital_point as (
    select
        care_location_id,
        jurisdiction_id,
        state_code,
        left(regexp_replace(coalesce(zip, ''), '\D', '', 'g'), 5)   as zip5,
        {{ normalize_address('address') }}                           as address_key,
        {{ normalize_org_name('name') }}                             as name_key
    from {{ ref('care_location') }}
    where kind = 'hospital'
),

point_match as (
    select ccn, care_location_id, jurisdiction_id
    from (
        select
            h.ccn, p.care_location_id, p.jurisdiction_id,
            count(*) over (partition by h.ccn) as n_points
        from h
        inner join hospital_point p
            on p.state_code = h.state_code
           and p.zip5 = h.zip5
           and (
               (p.address_key is not null and p.address_key = {{ normalize_address('h.address') }})
               or (p.name_key is not null and p.name_key = {{ normalize_org_name('h.hospital_name') }})
           )
    ) m
    where n_points = 1
),

-- A point can match two CCNs (two certifications at one campus); keep the point on neither rather than guess.
point_once as (
    select pm.*
    from point_match pm
    where (select count(*) from point_match x where x.care_location_id = pm.care_location_id) = 1
),

zip_county as (
    select distinct on (trim(zip))
        trim(zip)::text    as zip5,
        trim(county)::text as county_fips
    from {{ source('bronze', 'bronze_jurisdictions_zip_county') }}
    where nullif(trim(county), '') is not null
    order by trim(zip), res_ratio desc nulls last, tot_ratio desc nulls last, county
),

counties as (
    select fips_code, min(jurisdiction_id) as jurisdiction_id
    from {{ ref('jurisdictions') }}
    where jurisdiction_type = 'county'
    group by fips_code
),

states as (
    select state_code, max(name) as state
    from {{ ref('jurisdictions') }}
    where jurisdiction_type = 'state'
    group by state_code
)

select
    h.ccn::text                                                 as ccn,
    h.hospital_name::text                                       as hospital_name,
    h.address::text                                             as address,
    h.city::text                                                as city,
    h.state_code::varchar(2)                                    as state_code,
    s.state::text                                               as state,
    h.zip_code::text                                            as zip_code,
    h.county_name::text                                         as county_name,
    coalesce(pm.jurisdiction_id, c.jurisdiction_id)::text       as jurisdiction_id,
    (case
        when pm.jurisdiction_id is not null then 'point'
        when c.jurisdiction_id is not null then 'zip'
    end)::text                                                  as county_from,
    h.phone::text                                               as phone,
    h.hospital_type::text                                       as hospital_type,
    h.ownership::text                                           as ownership,
    h.emergency_services::boolean                               as emergency_services,
    pm.care_location_id::text                                   as care_location_id,
    h.dataset_id::text                                          as dataset_id,
    h.release_date::text                                        as release_date,
    h.source_url::text                                          as source_url,
    h.fetched_at::timestamptz                                   as fetched_at
from h
left join states s on s.state_code = h.state_code
left join point_once pm on pm.ccn = h.ccn
left join zip_county zc on zc.zip5 = h.zip5
left join counties c on c.fips_code = zc.county_fips
