/*
    Staging: HIFLD hospitals (#2549). Source: HIFLD "Hospitals" open layer (public U.S. government data)
    landed by ingestion.hifld.locations into bronze_locations. Grain: one row per hospital record
    (source_id). Only OPEN hospitals in a U.S. state or DC/territory with a 5-digit county FIPS are kept.
    A missing county FIPS falls back to the ZIP's primary county.
*/
with src as (
    select * from {{ source('bronze', 'bronze_locations') }}
    where lower(source_dataset) like 'hifld_hospitals%'
)

select
    s.source_id                                                        as hospital_id,
    nullif(btrim(s.raw_record ->> 'NAME'), '')                         as name,
    nullif(btrim(s.raw_record ->> 'TYPE'), '')                         as hospital_type,
    upper(nullif(btrim(s.raw_record ->> 'STATE'), ''))                 as state_code,
    left(nullif(btrim(s.raw_record ->> 'ZIP'), ''), 5)                 as zip,
    coalesce(
        case when btrim(s.raw_record ->> 'COUNTYFIPS') ~ '^[0-9]{5}$' then btrim(s.raw_record ->> 'COUNTYFIPS') end,
        z.county_fips
    )                                                                  as county_fips,
    nullif(btrim(s.raw_record ->> 'BEDS'), '')::integer                as beds,
    s.source_dataset,
    s.loaded_at::date                                                  as fetched_date
from src as s
left join {{ ref('stg_zip_primary_county') }} as z
    on z.zip = left(nullif(btrim(s.raw_record ->> 'ZIP'), ''), 5)
where upper(coalesce(s.raw_record ->> 'STATUS', '')) = 'OPEN'
  and nullif(btrim(s.raw_record ->> 'NAME'), '') is not null
