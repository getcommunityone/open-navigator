{{ config(materialized='view') }}

/*
    Staging: daily YouTube video statistics snapshots (#1887).
    Grain: one row per (video_id, snapshot_date).
*/

select
    video_id::text                   as video_id,
    snapshot_date::date              as snapshot_date,
    view_count::bigint               as view_count,
    like_count::bigint               as like_count,
    comment_count::bigint            as comment_count,
    captured_at::timestamptz         as captured_at
from {{ source('bronze', 'bronze_youtube_video_stats_snapshot') }}
where video_id is not null
  and snapshot_date is not null
