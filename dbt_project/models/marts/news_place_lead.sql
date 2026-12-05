{{ config(materialized='table', tags=['marts', 'news', 'leads']) }}

/*
    Places the news names that our crawls may not cover (#1784). Grain: one row per jurisdiction
    that a headline named in the last 30 days (news_item_jurisdiction.named_in_title, story_at).
    A work list for a person, in gold only. Nothing starts a crawl from it.

    stories          stories whose headline names the place, last 30 days
    meeting_stories  of those, the headline reports a local government body acting. Jev's answer where Jev has
                     read the headline (stg_jev__news_headline_screen, #1803); for a story Jev has not read yet,
                     a meeting word in the headline (seed news_meeting_term) as a whole word
    screened_stories of those, how many Jev has read: meeting_stories is firm when this equals stories
    youtube_channels channels we know for the place: events_channels_search (not flagged junk, not
                     marked non-government) and the channels of its videos
    videos_held      videos we hold for the place (bronze_event_youtube, junk channels left out)
    newest_video_date the newest video's date, never a future one
    lead_kind        covered:      a video dated in the last 60 days
                     crawl:        we know a channel or hold older videos, but none dated in the last 60 days
                     find_channel: no channel known and no video held
    Relative dates are as of the build.
*/

with jev as (
    -- A story is one URL; Jev's answer is stored per landed row, so read it through the URL.
    select s.url, bool_or(h.is_local_government_action) as is_local_government_action
    from {{ ref('stg_jev__news_headline_screen') }} as h
    join {{ ref('stg_news_item') }} as s on s.news_item_id = h.news_item_id
    group by s.url
),

named as (
    select
        nij.jurisdiction_id,
        n.news_item_id,
        n.title,
        n.url,
        n.story_at,
        n.topic_query_ids,
        (jev.url is not null)                                   as screened,
        coalesce(
            jev.is_local_government_action,
            exists (
                select 1 from {{ ref('news_meeting_term') }} as t
                where n.title ~* ('\m' || t.term || '\M')
            )
        )                                                       as is_meeting_story
    from {{ ref('news_item_jurisdiction') }} as nij
    join {{ ref('news_item') }} as n on n.news_item_id = nij.news_item_id
    left join jev on jev.url = n.url
    where nij.named_in_title
      and n.story_at >= now() - interval '30 days'
),

stories as (
    select
        jurisdiction_id,
        count(*)::int                                                   as stories,
        count(*) filter (where is_meeting_story)::int                   as meeting_stories,
        count(*) filter (where screened)::int                           as screened_stories,
        (array_agg(title order by story_at desc, news_item_id))[1]      as latest_story_title,
        (array_agg(url order by story_at desc, news_item_id))[1]        as latest_story_url,
        max(story_at)                                                   as latest_story_at
    from named
    group by jurisdiction_id
),

topics as (
    select jurisdiction_id, array_agg(distinct t order by t) as topic_query_ids
    from named, lateral unnest(topic_query_ids) as t
    group by jurisdiction_id
),

junk_channels as (
    select distinct nullif(btrim(channel_id), '') as channel_id
    from {{ source('bronze', 'bronze_youtube_channel_classification') }}
    where nullif(btrim(channel_id), '') is not null
      and (is_junk is true or is_government is false)
),

videos as (
    select
        b.jurisdiction_id,
        b.channel_id,
        b.video_id,
        least(coalesce(b.event_date, b.published_at::date), current_date) as video_date
    from {{ source('bronze', 'bronze_event_youtube') }} as b
    where b.jurisdiction_id is not null
      and not exists (select 1 from junk_channels as jc where jc.channel_id = b.channel_id)
),

video_rollup as (
    select
        jurisdiction_id,
        count(distinct video_id)::int                       as videos_held,
        max(video_date)                                     as newest_video_date
    from videos
    group by jurisdiction_id
),

channels as (
    select c.jurisdiction_id, c.channel_id
    from (
        select unnest(array_append(coalesce(e.jurisdiction_ids, array[]::text[]), e.jurisdiction_id)) as jurisdiction_id,
               e.channel_id
        from {{ ref('events_channels_search') }} as e
        where coalesce(e.flagged_as_junk, false) = false
          and e.is_government is not false
    ) as c
    where c.jurisdiction_id is not null
    union
    select jurisdiction_id, channel_id from videos where channel_id is not null
),

channel_rollup as (
    select jurisdiction_id, count(distinct channel_id)::int as youtube_channels
    from channels
    group by jurisdiction_id
)

select
    s.jurisdiction_id::text                                         as jurisdiction_id,
    j.display_name::text                                            as jurisdiction_name,
    j.state_code::text                                              as state_code,
    j.state_name::text                                              as state,
    s.stories::int                                                  as stories,
    s.meeting_stories::int                                          as meeting_stories,
    s.screened_stories::int                                         as screened_stories,
    coalesce(t.topic_query_ids, array[]::text[])::text[]            as topic_query_ids,
    s.latest_story_title::text                                      as latest_story_title,
    s.latest_story_url::text                                        as latest_story_url,
    s.latest_story_at::timestamptz                                  as latest_story_at,
    coalesce(c.youtube_channels, 0)::int                            as youtube_channels,
    coalesce(v.videos_held, 0)::int                                 as videos_held,
    v.newest_video_date::date                                       as newest_video_date,
    (case
        when v.newest_video_date >= current_date - 60 then 'covered'
        when coalesce(c.youtube_channels, 0) > 0 or coalesce(v.videos_held, 0) > 0 then 'crawl'
        else 'find_channel'
    end)::text                                                      as lead_kind
from stories as s
join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = s.jurisdiction_id
left join topics as t on t.jurisdiction_id = s.jurisdiction_id
left join video_rollup as v on v.jurisdiction_id = s.jurisdiction_id
left join channel_rollup as c on c.jurisdiction_id = s.jurisdiction_id
