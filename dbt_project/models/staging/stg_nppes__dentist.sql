/*
    Staging: CMS NPPES active dental providers (#2549). Source: bronze_nppes_dentist (practice location only).
    Grain: one row per NPI. County: the practice ZIP's primary county from the HUD crosswalk.
*/
select
    d.npi::text                    as npi,
    d.entity_type,
    d.organization_name,
    d.taxonomy_codes,
    d.practice_street              as address,
    d.practice_city                as city,
    d.practice_state_code::text    as state_code,
    d.practice_zip::text           as zip,
    z.county_fips,
    d.source_file,
    d.source_url,
    d.fetched_at::date             as fetched_date
from {{ source('bronze', 'bronze_nppes_dentist') }} as d
left join {{ ref('stg_zip_primary_county') }} as z on z.zip = d.practice_zip::text
