{{ config(materialized='view', tags=['staging', 'news']) }}

/*
    Local news sites from the Internet Archive's Local News – U.S. seed list (#4896), with what each one's newest
    saved homepage declares. Grain: one row per site_key (the host, or host/state/town on Patch).
    patch_state_slug / patch_town_slug: the two path segments of a Patch town page, else null.
*/

select
    s.site_key::text                                                          as site_key,
    s.site_url::text                                                          as site_url,
    s.host::text                                                              as host,
    case when s.site_key like 'patch.com/%/%' then split_part(s.site_key, '/', 2) end::text as patch_state_slug,
    case when s.site_key like 'patch.com/%/%' then split_part(s.site_key, '/', 3) end::text as patch_town_slug,
    nullif(btrim(h.title), '')::text                                          as home_title,
    nullif(btrim(h.site_name), '')::text                                      as home_site_name,
    nullif(btrim(h.description), '')::text                                    as home_description,
    nullif(btrim(h.locality), '')::text                                       as home_locality,
    nullif(btrim(h.region), '')::text                                         as home_region,
    h.capture_at::timestamptz                                                 as home_capture_at,
    h.articles::int                                                           as articles_last_run,
    h.fetched_at::timestamptz                                                 as home_fetched_at
from {{ source('bronze', 'bronze_ia_local_news_site') }} as s
left join {{ source('bronze', 'bronze_ia_local_news_site_home') }} as h on h.site_key = s.site_key
