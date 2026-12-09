/*
    Staging: American Job Centers from the U.S. Department of Labor / CareerOneStop file (#2709).
    Source: bronze.bronze_job_resource_raw (source_dataset = 'ajc'), landed by ingestion.careeronestop.job_resources.
    Grain: one row per center (source_record_id = the file's ID).

    Only center-level fields are read. The file's veteran, business and youth service representatives (names, phones,
    emails) and its geocodio latitude and longitude stay in bronze and are never read here.
*/

with src as (
    select source_record_id, record as r, source_file_date
    from {{ source('bronze', 'bronze_job_resource_raw') }}
    where source_dataset = 'ajc'
)

select
    source_record_id::text                                                    as source_record_id,
    nullif(btrim(r ->> 'Name of Center'), '')                                 as name,
    case when r ->> 'Program Type' ilike 'Comprehensive%' then 'american_job_center_comprehensive'
         when r ->> 'Program Type' ilike 'Affiliate%' then 'american_job_center_affiliate' end as resource_type,
    nullif(btrim(r ->> 'Address1'), '')                                       as address_line1,
    nullif(btrim(r ->> 'Address2'), '')                                       as address_line2,
    nullif(btrim(r ->> 'City'), '')                                           as city,
    case when upper(btrim(r ->> 'State')) ~ '^[A-Z]{2}$' then upper(btrim(r ->> 'State')) end as state_code,
    case when btrim(r ->> 'Zip Code') ~ '^[0-9]{5}' then left(btrim(r ->> 'Zip Code'), 5) end as zip,
    nullif(btrim(r ->> 'Phone'), '')                                          as phone,
    case when btrim(r ->> 'Web Site URL') ~* '^https?://' then btrim(r ->> 'Web Site URL') end as website_url,
    coalesce(upper(btrim(r ->> 'Center Closure Y/N')), 'N') = 'Y'             as is_closed,
    source_file_date                                                          as source_updated_at
from src
