{{
    config(
        materialized='table',
        indexes=[
            {'columns': ['video_id'], 'type': 'btree'},
            {'columns': ['channel_id'], 'type': 'btree'}
        ],
        tags=['intermediate', 'youtube', 'viral']
    )
}}

/*
    int_youtube__channel_view_baseline — per-video view counts, multi-day
    snapshot deltas, and channel-relative standard-deviation z-scores (#1887).

    Grain: one row per video_id (placed meeting videos with view_count).
*/

with

ranked_snapshots as (
    select
        video_id,
        snapshot_date,
        view_count,
        like_count,
        comment_count,
        row_number() over (
            partition by video_id
            order by snapshot_date desc
        ) as rn
    from {{ ref('stg_youtube__video_stats_snapshot') }}
    where view_count is not null
),

latest_snap as (
    select * from ranked_snapshots where rn = 1
),

prev_snap as (
    select * from ranked_snapshots where rn = 2
),

videos as (
    select distinct on (y.video_id)
        y.video_id,
        y.title                                         as event_title,
        y.event_date,
        y.state_code,
        y.state,
        y.city,
        y.jurisdiction_name,
        y.channel_id,
        y.video_url,
        coalesce(ls.view_count, y.view_count)::bigint   as view_count,
        coalesce(ls.like_count, y.like_count)::bigint   as like_count,
        ls.comment_count::bigint                        as comment_count,
        ls.snapshot_date                                as snapshot_date,
        case
            when ls.view_count is not null and ps.view_count is not null
            then (ls.view_count - ps.view_count)::bigint
        end                                             as view_delta,
        case
            when ls.snapshot_date is not null and ps.snapshot_date is not null
            then (ls.snapshot_date - ps.snapshot_date)::integer
        end                                             as view_delta_days
    from {{ ref('event_youtube_with_jurisdiction') }} y
    left join latest_snap ls on ls.video_id = y.video_id
    left join prev_snap ps on ps.video_id = y.video_id
    where y.video_id is not null
      and y.channel_id is not null
      and y.state_code is not null
      and coalesce(ls.view_count, y.view_count) is not null
    order by y.video_id, y.last_updated desc nulls last
),

channel_stats as (
    select
        channel_id,
        count(*)::integer                               as channel_video_count,
        avg(view_count)::numeric(12, 2)                 as channel_mean_views,
        stddev_samp(view_count)::numeric(12, 2)         as channel_stddev_views
    from videos
    group by channel_id
    having count(*) >= 5
       and stddev_samp(view_count) > 0
)

select
    v.video_id,
    v.event_title,
    v.event_date,
    v.state_code,
    v.state,
    v.city,
    v.jurisdiction_name,
    v.channel_id,
    v.video_url,
    v.view_count,
    v.like_count,
    v.comment_count,
    v.view_delta,
    v.view_delta_days,
    v.snapshot_date,
    cs.channel_video_count,
    cs.channel_mean_views,
    cs.channel_stddev_views,
    round(((v.view_count - cs.channel_mean_views) / cs.channel_stddev_views)::numeric, 2) as view_z_score
from videos v
join channel_stats cs
    on cs.channel_id = v.channel_id
