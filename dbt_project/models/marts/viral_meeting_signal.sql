{{
    config(
        materialized='table',
        indexes=[
            {'columns': ['viral_level', 'view_z_score'], 'type': 'btree'},
            {'columns': ['state_code'], 'type': 'btree'}
        ],
        on_schema_change='fail',
        tags=['marts', 'civic', 'youtube', 'viral', 'topic'],
        contract={'enforced': true}
    )
}}

/*
    public.viral_meeting_signal — meeting videos with statistically significant
    YouTube view spikes relative to their channel's baseline, enriched with
    clustered comment timestamps (privacy-safe: timestamps & counts only) (#1887).

    Viral level (1-5 stars based on standard deviations above channel mean):
      5 stars (★★★★★): z >= 20.0
      4 stars (★★★★☆): 10.0 <= z < 20.0
      3 stars (★★★☆☆): 5.0 <= z < 10.0
      2 stars (★★☆☆☆): 3.0 <= z < 5.0
      1 star  (★☆☆☆☆): 2.0 <= z < 3.0

    Requires view_count >= 500 and view_z_score >= 2.0 so tiny channels do not
    produce false positives.

    GRAIN: one row per video_id.
    PK   : video_id.
    TARGET: public.viral_meeting_signal (served via publish_public_serving).
*/

with

scored as (
    select
        b.video_id::text                                as video_id,
        b.event_title::text                             as event_title,
        b.event_date::date                              as event_date,
        b.state_code::text                              as state_code,
        b.state::text                                   as state,
        b.city::text                                    as city,
        b.jurisdiction_name::text                       as jurisdiction_name,
        b.channel_id::text                              as channel_id,
        b.video_url::text                               as video_url,
        b.view_count::bigint                            as view_count,
        b.comment_count::bigint                         as comment_count,
        b.like_count::bigint                            as like_count,
        b.view_delta::bigint                            as view_delta,
        b.view_delta_days::integer                      as view_delta_days,
        b.channel_mean_views::numeric(12, 2)            as channel_mean_views,
        b.channel_stddev_views::numeric(12, 2)          as channel_stddev_views,
        b.channel_video_count::integer                  as channel_video_count,
        b.view_z_score::numeric(8, 2)                   as view_z_score,
        case
            when b.view_z_score >= 20.0 then 5
            when b.view_z_score >= 10.0 then 4
            when b.view_z_score >= 5.0  then 3
            when b.view_z_score >= 3.0  then 2
            else 1
        end::integer                                    as viral_level,
        tc.peak_timestamp_seconds::integer              as peak_timestamp_seconds,
        tc.peak_timestamp_label::text                   as peak_timestamp_label,
        tc.peak_timestamp_mentions::integer             as peak_timestamp_mentions,
        tc.total_timestamp_mentions::integer            as total_timestamp_mentions,
        b.snapshot_date::date                           as snapshot_date
    from {{ ref('int_youtube__channel_view_baseline') }} b
    left join {{ ref('int_youtube__comment_timestamp_cluster') }} tc
        on tc.video_id = b.video_id
    where b.view_count >= 500
      and b.view_z_score >= 2.0
)

select
    video_id,
    event_title,
    event_date,
    state_code,
    state,
    city,
    jurisdiction_name,
    channel_id,
    video_url,
    view_count,
    comment_count,
    like_count,
    view_delta,
    view_delta_days,
    channel_mean_views,
    channel_stddev_views,
    channel_video_count,
    view_z_score,
    viral_level,
    (repeat('★', viral_level) || repeat('☆', 5 - viral_level))::text as viral_stars,
    peak_timestamp_seconds,
    peak_timestamp_label,
    peak_timestamp_mentions,
    total_timestamp_mentions,
    case
        when peak_timestamp_seconds is not null and video_url is not null
        then video_url || '&t=' || peak_timestamp_seconds::text || 's'
    end::text                                           as peak_timestamp_url,
    (
        to_char(view_count, 'FM999,999,999,999')
        || ' views vs. '
        || to_char(round(channel_mean_views), 'FM999,999,999,999')
        || ' channel avg ('
        || view_z_score::text
        || 'σ · '
        || repeat('★', viral_level) || repeat('☆', 5 - viral_level)
        || ')'
        || case
            when view_delta is not null and view_delta > 0 and view_delta_days is not null
            then ' · +' || to_char(view_delta, 'FM999,999,999,999')
                 || ' in ' || view_delta_days::text || 'd'
            else ''
           end
        || case
            when peak_timestamp_label is not null
            then ' · Peak moment at ' || peak_timestamp_label
                 || ' (' || peak_timestamp_mentions::text || ' mentions)'
            else ''
           end
    )::text                                             as evidence_summary,
    snapshot_date
from scored
