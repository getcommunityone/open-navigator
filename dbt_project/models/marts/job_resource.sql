{#- Indexes use dbt's indexes config (named per build). A fixed-name "create index if not exists" post_hook is skipped on rebuild while the old table holds the name, and the index is lost with it (#2900). -#}
{{ config(
    materialized='table',
    indexes=[
        {'columns': ['state_code']},
        {'columns': ['latitude', 'longitude']},
        {'columns': ['zip']},
    ],
) }}
/*
    American Job Centers, where people look for work and are served in person (#2709).
    Grain: one row per center (resource_id = 'ajc:<ID in the Department of Labor file>').

    Source: U.S. Department of Labor / CareerOneStop, "Comprehensive and Affiliate American Job Centers"
    (stg_careeronestop__job_center). Job clubs have no downloadable file and aren't here.

    Placement: our own geocoding of the public address (bronze.bronze_job_resource_geocode): the US Census batch
    geocoder first, then OpenStreetMap Nominatim for the Census misses (geocode_source says which). The file's
    own latitude and longitude (geocodio) are never used. A center with no match keeps null latitude and longitude.
    Centers marked closed in the file are left out.
    Only center-level fields are served: never the file's veteran, business or youth service representatives.
*/

select
    'ajc:' || s.source_record_id                                  as resource_id,
    s.resource_type::text                                         as resource_type,
    s.name::text                                                  as name,
    s.address_line1::text                                         as address_line1,
    s.address_line2::text                                         as address_line2,
    s.city::text                                                  as city,
    s.state_code::text                                            as state_code,
    {{ state_code_to_name('s.state_code') }}::text                as state,
    s.zip::text                                                   as zip,
    s.phone::text                                                 as phone,
    s.website_url::text                                           as website_url,
    case when g.match_status = 'match' then g.latitude end::double precision  as latitude,
    case when g.match_status = 'match' then g.longitude end::double precision as longitude,
    case when g.match_status = 'match' then g.geocode_source end::text        as geocode_source,
    'ajc'::text                                                   as source_dataset,
    s.source_updated_at::date                                     as source_updated_at
from {{ ref('stg_careeronestop__job_center') }} s
left join {{ source('bronze', 'bronze_job_resource_geocode') }} g
    on g.resource_id = 'ajc:' || s.source_record_id
where not s.is_closed
  and s.name is not null
  and s.resource_type is not null
