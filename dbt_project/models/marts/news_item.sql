{{ config(materialized='table', tags=['marts', 'news']) }}

/*
    News and podcast items we hold (#1672, #1784). Grain: one row per canonical URL.
    Bronze rows that share a URL collapse into one: news_item_id is the id of the row first
    seen, sources lists every source that found the URL. Built in gold only; nothing here is
    served from public until the API step. No passage columns yet (news_item_passage comes later).
    topic_query_ids: the curated topics the story was fetched for, all sources together.
*/

with ranked as (
    select
        s.*,
        row_number() over (partition by s.url order by s.first_seen_at, s.news_item_id)  as pick
    from {{ ref('stg_news_item') }} as s
    where s.url is not null
),

rolled as (
    select
        url,
        array_agg(distinct source order by source)                                 as sources,
        min(first_seen_at)                                                         as first_seen_at,
        max(last_seen_at)                                                          as last_seen_at,
        min(news_item_id) filter (where pick = 1)                                  as news_item_id,
        coalesce(array_agg(distinct t order by t) filter (where t is not null), array[]::text[]) as topic_query_ids
    from ranked
    left join lateral unnest(ranked.topic_query_ids) as u(t) on true
    group by url
)

select
    r.news_item_id::text                  as news_item_id,
    r.source::text                        as source,
    rolled.sources::text[]                as sources,
    r.media_type::text                    as media_type,
    r.outlet_key::text                    as outlet_key,
    r.url::text                           as url,
    r.title::text                         as title,
    r.publisher::text                     as publisher,
    r.published_at::timestamptz           as published_at,
    r.story_at::timestamptz               as story_at,
    r.snippet::text                       as snippet,
    r.language::text                      as language,
    r.audio_url::text                     as audio_url,
    r.transcript_url::text                as transcript_url,
    rolled.topic_query_ids::text[]        as topic_query_ids,
    rolled.first_seen_at::timestamptz     as first_seen_at,
    rolled.last_seen_at::timestamptz      as last_seen_at
from rolled
-- By id, not by url to the picked rows: that join compared every link with every other one, for minutes.
join {{ ref('stg_news_item') }} as r on r.news_item_id = rolled.news_item_id
