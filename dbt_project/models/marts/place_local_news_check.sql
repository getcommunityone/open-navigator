{{ config(
    materialized='table',
    tags=['marts', 'news', 'api']
) }}

/*
    place_local_news_check (#5673): when each place's local news sites were last read, so its pages can say
    "News last checked Dec 30". Grain: one row per jurisdiction_id. PK jurisdiction_id.

    A place's sites are the ones whose home it is (int_ia_local_news_site__place) and the ones with a story about it
    (place_local_news). A site is read two ways, and the newest read counts:
      the paper's own feed (source 'outlet_rss'): the last read that listed a story (last_seen_at);
      the Internet Archive: the last read that answered (stg_ia_local_news__site.home_fetched_at), for a site whose
      saved homepage we have ever read.
    A place with no site, or whose sites were never read, has no row: the API then says nothing about the time.
*/

with feed_outlets as (
    select
        outlet_key,
        regexp_replace(lower(split_part(regexp_replace(website_url, '^https?://', ''), '/', 1)), '^www\.', '') as host
    from {{ ref('news_outlet') }}
    where website_url is not null
),

site_read as (
    select f.host as site_key, s.last_seen_at as checked_at
    from {{ ref('stg_news_item') }} as s
    join feed_outlets as f on f.outlet_key = s.outlet_key
    where s.source = 'outlet_rss'

    union all

    select site_key, home_fetched_at
    from {{ ref('stg_ia_local_news__site') }}
    where home_capture_at is not null
),

site_place as (
    select site_key, jurisdiction_id from {{ ref('int_ia_local_news_site__place') }}
    union
    select site_key, jurisdiction_id from {{ ref('place_local_news') }}
)

select
    p.jurisdiction_id::text             as jurisdiction_id,
    max(r.checked_at)::timestamptz      as checked_at,
    j.state_code::text                  as state_code,
    j.state_name::text                  as state
from site_place as p
join site_read as r on r.site_key = p.site_key
join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = p.jurisdiction_id
group by p.jurisdiction_id, j.state_code, j.state_name
