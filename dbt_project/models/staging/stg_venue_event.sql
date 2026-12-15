{{ config(materialized='view') }}

/*
    Staging: venue calendar listings (#3380), typed from bronze.bronze_venue_event. One row per listing per page
    version (venue_id, source_event_key, raw_html_sha256). The year inference happened at load (date_inferred).
*/

select
    venue_id::text                          as venue_id,
    source_event_key::text                  as source_event_key,
    raw_html_sha256::text                   as raw_html_sha256,
    nullif(btrim(title), '')::text          as title,
    nullif(btrim(subtitle), '')::text       as subtitle,
    date_text::text                         as date_text,
    event_date::date                        as event_date,
    coalesce(date_inferred, false)          as date_inferred,
    gates_time::time                        as gates_time,
    start_time::time                        as start_time,
    nullif(btrim(ticket_url), '')::text     as ticket_url,
    source_url::text                        as source_url,
    read_method::text                       as read_method,
    fetched_at::timestamptz                 as fetched_at,
    first_fetched_at::timestamptz           as first_fetched_at
from {{ source('bronze', 'bronze_venue_event') }}
