/*
    The nearest street address of a data center site with a point and no address of its own (#3482), typed.
    Grain: one row per site. Rows with no address found are dropped here.
*/
select
    data_center_site_id::text             as data_center_site_id,
    nullif(trim(address), '')::text       as address,
    address_source::text                  as address_source,
    fetched_at::timestamptz               as fetched_at
from {{ source('bronze', 'bronze_data_center_site_address') }}
where nullif(trim(address), '') is not null
