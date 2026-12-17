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
    first_fetched_at::timestamptz           as first_fetched_at
from {{ source('bronze', 'bronze_city_event') }}
