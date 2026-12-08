/*
    The buildings found near each data center site (#2557). Grain: one row per (site, building).
*/
select
    data_center_site_id::text as data_center_site_id,
    structure_uuid::text      as structure_uuid,
    radius_m::integer         as radius_m,
    fetched_at::timestamptz   as fetched_at
from {{ source('bronze', 'bronze_data_center_structure_candidate') }}
