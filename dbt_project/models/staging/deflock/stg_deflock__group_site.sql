{{ config(materialized='view') }}

/*
    Staging: what each local anti-Flock group's own website says about itself (#2237). One row per group (the
    newest read of its link). description is the page's meta description or first paragraph, at most 300
    characters, with emails and phone numbers already stripped. Nothing is filled in.
*/

select distinct on (group_key)
    group_key::text                             as group_key,
    url::text                                   as url,
    nullif(btrim(description), '')::text        as description,
    events::jsonb                               as events,
    http_status::integer                        as http_status,
    source_url::text                            as source_url,
    fetched_at::timestamptz                     as fetched_at
from {{ source('bronze', 'bronze_deflock_group_site') }}
order by group_key, fetched_at desc, url
