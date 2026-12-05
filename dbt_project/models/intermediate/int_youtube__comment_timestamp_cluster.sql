{{
    config(
        materialized='table',
        indexes=[
            {'columns': ['video_id'], 'type': 'btree'}
        ],
        tags=['intermediate', 'youtube', 'viral']
    )
}}

/*
    int_youtube__comment_timestamp_cluster — clusters privacy-safe YouTube
    comment timestamps into 30-second buckets per video_id to identify the
    most-shared moment (#1887).

    Grain: one row per video_id (peak cluster + total timestamp mentions).
*/

with

bucketed as (
    select
        video_id,
        (timestamp_seconds / 30) * 30                   as bucket_seconds,
        sum(mention_count)::integer                     as cluster_mentions,
        min(timestamp_seconds)                          as rep_timestamp_seconds
    from {{ ref('stg_youtube__comment_timestamp') }}
    group by video_id, (timestamp_seconds / 30) * 30
),

-- Pick the exact timestamp inside the winning 30s bucket with the most mentions
rep_ts as (
    select distinct on (t.video_id, (t.timestamp_seconds / 30) * 30)
        t.video_id,
        (t.timestamp_seconds / 30) * 30                 as bucket_seconds,
        t.timestamp_seconds                             as peak_timestamp_seconds,
        t.timestamp_label                               as peak_timestamp_label
    from {{ ref('stg_youtube__comment_timestamp') }} t
    order by t.video_id, (t.timestamp_seconds / 30) * 30, t.mention_count desc, t.timestamp_seconds asc
),

totals as (
    select
        video_id,
        sum(mention_count)::integer                     as total_timestamp_mentions
    from {{ ref('stg_youtube__comment_timestamp') }}
    group by video_id
),

ranked_clusters as (
    select
        b.video_id,
        r.peak_timestamp_seconds,
        r.peak_timestamp_label,
        b.cluster_mentions                              as peak_timestamp_mentions,
        tot.total_timestamp_mentions,
        row_number() over (
            partition by b.video_id
            order by b.cluster_mentions desc, r.peak_timestamp_seconds asc
        ) as rn
    from bucketed b
    join rep_ts r
        on r.video_id = b.video_id
       and r.bucket_seconds = b.bucket_seconds
    join totals tot
        on tot.video_id = b.video_id
)

select
    video_id,
    peak_timestamp_seconds,
    peak_timestamp_label,
    peak_timestamp_mentions,
    total_timestamp_mentions
from ranked_clusters
where rn = 1
