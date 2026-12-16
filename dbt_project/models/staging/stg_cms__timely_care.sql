{{ config(materialized='view', tags=['staging', 'cms', 'hospital_ed_time']) }}

/*
    stg_cms__timely_care (#3136): bronze_cms_timely_care cleaned for hospital_ed_time. One row per hospital
    (CMS certification number, CCN) x measure x period end, as in bronze.

    ccn is the 6-character CMS certification number, trimmed and upper-cased (CCNs can carry letters). minutes stays
    null where CMS reports no number ("Not Available"); the mart drops those rows, it never turns them into 0.
*/

select
    upper(btrim(facility_id))::varchar(10)          as ccn,
    nullif(btrim(facility_name), '')                as hospital_name,
    nullif(btrim(address), '')                      as address,
    nullif(btrim(city), '')                         as city,
    upper(nullif(btrim(state_code), ''))::varchar(2) as state_code,
    nullif(btrim(zip_code), '')                     as zip_code,
    btrim(measure_id)                               as measure_id,
    nullif(btrim(measure_name), '')                 as measure_name,
    minutes,
    sample,
    nullif(btrim(footnote), '')                     as footnote,
    start_date                                      as period_start,
    end_date                                        as period_end,
    dataset_id,
    release_date,
    source_url,
    fetched_at
from {{ source('bronze', 'bronze_cms_timely_care') }}
where nullif(btrim(facility_id), '') is not null
