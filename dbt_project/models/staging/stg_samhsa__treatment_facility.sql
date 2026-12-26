/*
    Staging: SAMHSA FindTreatment.gov facilities (#2354, #2549). Source: bronze_samhsa_treatment_facility
    (the export lists a facility once per type). Grain: one row per facility listing (facility_key), newest
    load only. care_type: MH -> mental_health; SA and OTP (opioid treatment programs) -> addiction.
    County: ZIP's primary county from the HUD crosswalk.
*/
with src as (
    select * from {{ source('bronze', 'bronze_samhsa_treatment_facility') }}
),

newest as (select max(last_seen_at) as last_seen_at from src)

select
    s.facility_key,
    nullif(btrim(s.record ->> 'name1'), '')                            as name,
    nullif(btrim(s.record ->> 'street1'), '')                          as address,
    nullif(btrim(s.record ->> 'city'), '')                             as city,
    case when upper(btrim(s.record ->> 'state')) ~ '^[A-Z]{2}$' then upper(btrim(s.record ->> 'state')) end as state_code,
    left(btrim(s.record ->> 'zip'), 5)                                 as zip,
    nullif(btrim(s.record ->> 'phone'), '')                            as phone,
    case
        when btrim(s.record ->> 'website') ~* '^https?://' then btrim(s.record ->> 'website')
        when btrim(s.record ->> 'website') ~* '^www\.' then 'https://' || btrim(s.record ->> 'website')
    end                                                                as website_url,
    case when s.record ->> 'latitude' ~ '^-?[0-9]+(\.[0-9]+)?$' then (s.record ->> 'latitude')::double precision end as latitude,
    case when s.record ->> 'longitude' ~ '^-?[0-9]+(\.[0-9]+)?$' then (s.record ->> 'longitude')::double precision end as longitude,
    s.record ->> 'typeFacility'                                        as type_facility,
    case s.record ->> 'typeFacility'
        when 'MH' then 'mental_health'
        when 'SA' then 'addiction'
        when 'OTP' then 'addiction'
    end                                                                as care_type,
    z.county_fips,
    s.source_url,
    s.last_seen_at::date                                               as fetched_date
from src as s
cross join newest as n
left join {{ ref('stg_zip_primary_county') }} as z on z.zip = left(btrim(s.record ->> 'zip'), 5)
where s.last_seen_at = n.last_seen_at
  and nullif(btrim(s.record ->> 'name1'), '') is not null
  and s.record ->> 'typeFacility' in ('MH', 'SA', 'OTP')
