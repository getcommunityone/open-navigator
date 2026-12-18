{{ config(materialized='view', tags=['staging', 'cms', 'hospital']) }}

/*
    stg_cms__hospital_general (#2623): bronze_cms_hospital_general cleaned for the hospital mart. One row per
    Medicare-certified hospital, keyed by its CMS certification number (CCN), as CMS publishes it. Nothing is filled in:
    a blank stays null, and emergency_services is null when CMS doesn't say.
*/

select
    upper(btrim(facility_id))::varchar(10)                      as ccn,
    btrim(facility_name)                                        as hospital_name,
    nullif(btrim(address), '')                                  as address,
    nullif(btrim(city), '')                                     as city,
    upper(nullif(btrim(state_code), ''))::varchar(2)            as state_code,
    nullif(btrim(zip_code), '')                                 as zip_code,
    nullif(left(regexp_replace(coalesce(zip_code, ''), '\D', '', 'g'), 5), '') as zip5,
    nullif(btrim(county_parish), '')                            as county_name,
    nullif(btrim(phone), '')                                    as phone,
    nullif(btrim(hospital_type), '')                            as hospital_type,
    nullif(btrim(ownership), '')                                as ownership,
    emergency_services,
    dataset_id,
    release_date,
    source_url,
    fetched_at
from {{ source('bronze', 'bronze_cms_hospital_general') }}
where nullif(btrim(facility_id), '') is not null
  and nullif(btrim(facility_name), '') is not null
