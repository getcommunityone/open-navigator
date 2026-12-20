{{
  config(
    materialized='table',
    tags=['marts', 'news'],
    indexes=[
      {'columns': ['news_meeting_link_id'], 'unique': True},
      {'columns': ['news_item_id'], 'type': 'btree'},
      {'columns': ['video_id'], 'type': 'btree'},
      {'columns': ['jurisdiction_id'], 'type': 'btree'}
    ]
  )
}}

/*
    gold.news_meeting_link (#3038, SRC-7.1): deterministic links from a local news story to a
    meeting it reports on (article -> meeting; headline, URL, and date only — no article body text
    and no private-person profiling).

    GRAIN: one row per (news_item_id, video_id, topic_id).
    PK   : news_meeting_link_id = md5(news_item_id || '|' || video_id || '|' || topic_id::text)
    FKs  : news_item_id -> news_item, jurisdiction_id -> jurisdictions,
           topic_id -> civicsearch_topic (relationships test; seed/no-unique guard).

    Match rule (`place_topic_action_14d`):
      * Same jurisdiction (exact state_code + lower(jurisdiction_name) = lower(j.name))
      * Same curated topic (civicsearch_topic.query_id = news_place_topic_item.topic_slug)
      * Place named in the headline (named_in_title = true)
      * Headline names local-government action (council, commission, board, vote/voted, ordinance,
        zoning, moratorium, hearing, approved, denied, resolution, budget, planning)
      * Excludes Washington, DC (national politics noise per 2026-12-10 probe)
      * Published 0 to 14 days after the meeting date
      * Excludes school board recordings (NOT EXISTS against int_school_board_recording)

    Local gold only (NOT tagged 'serving'): waits for local-paper feeds (#1683) and API/UI wiring
    with the "In the news" badge and ⓘ explanation.
*/

with news as (
    select
        n.news_item_id,
        n.jurisdiction_id,
        n.state_code,
        n.state,
        n.topic_slug,
        ct.topic_id,
        n.title                         as news_title,
        n.publisher,
        n.url                           as news_url,
        n.published_at                  as news_published_at,
        n.published_at::date            as news_date,
        lower(j.name)                   as jname
    from {{ ref('news_place_topic_item') }} as n
    inner join {{ ref('jurisdictions') }} as j
        on j.jurisdiction_id = n.jurisdiction_id
    inner join {{ ref('civicsearch_topic') }} as ct
        on ct.query_id = n.topic_slug
    where n.published_at is not null
      and n.named_in_title is true
      and coalesce(n.state_code, '') <> 'DC'
      and n.title ~* '\m(council|commission|board|vote|voted|ordinance|zoning|moratorium|hearing|approved|denied|resolution|budget|planning)\M'
),

matched as (
    select distinct on (n.news_item_id, l.video_id, n.topic_id)
        md5(n.news_item_id || '|' || l.video_id || '|' || n.topic_id::text)::text  as news_meeting_link_id,
        n.news_item_id::text                                                       as news_item_id,
        l.video_id::text                                                           as video_id,
        n.topic_id::integer                                                        as topic_id,
        n.topic_slug::text                                                         as topic_slug,
        n.jurisdiction_id::text                                                    as jurisdiction_id,
        n.state_code::varchar                                                      as state_code,
        n.state::text                                                              as state,
        l.event_date::date                                                         as event_date,
        (n.news_date - l.event_date)::integer                                      as days_after_meeting,
        l.event_title::text                                                        as meeting_title,
        l.video_url::text                                                          as video_url,
        l.start_seconds::numeric                                                   as start_seconds,
        l.n_keyword_hits::integer                                                  as n_keyword_hits,
        n.news_title::text                                                         as news_title,
        n.publisher::text                                                          as publisher,
        n.news_url::text                                                           as news_url,
        n.news_published_at::timestamptz                                           as news_published_at,
        'place_topic_action_14d'::text                                             as match_rule
    from news as n
    inner join {{ ref('topic_transcript_link') }} as l
        on l.topic_id = n.topic_id
       and l.state_code = n.state_code
       and lower(l.jurisdiction_name) = n.jname
       and n.news_date >= l.event_date
       and n.news_date <= l.event_date + 14
    where not exists (
        select 1
        from {{ ref('int_school_board_recording') }} as sb
        where sb.video_id = l.video_id
    )
    order by
        n.news_item_id,
        l.video_id,
        n.topic_id,
        l.n_keyword_hits desc nulls last,
        l.start_seconds asc nulls last
)

select *
from matched
