{{ config(materialized='view') }}

/*
    Staging: city event calendar listings (#4397), typed from bronze.bronze_city_event. One row per listing per page
    version (city_calendar_id, source_event_key, raw_html_sha256).
*/

select
    city_calendar_id::text                  as city_calendar_id,
    source_event_key::text                  as source_event_key,
    raw_html_sha256::text                   as raw_html_sha256,
    nullif(btrim(title), '')::text          as title,
    date_text::text                         as date_text,
    event_date::date                        as event_date,
    event_end_date::date                    as event_end_date,
    start_time::time                        as start_time,
    nullif(btrim(ticket_url), '')::text     as ticket_url,
    nullif(btrim(linked_url), '')::text     as linked_url,
    source_url::text                        as source_url,
    listing_url::text                       as listing_url,
    fetched_at::timestamptz                 as fetched_at,
    first_fetched_at::timestamptz           as first_fetched_at,
    coalesce(kept, true)::boolean           as kept,
    nullif(btrim(drop_reason), '')::text    as drop_reason,
    nullif(btrim(location_text), '')::text  as location_text,
    nullif(btrim(address_text), '')::text   as address_text,
    read_method::text                       as read_method
from {{ source('bronze', 'bronze_city_event') }}
