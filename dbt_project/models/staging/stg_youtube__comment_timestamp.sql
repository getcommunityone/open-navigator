{{ config(materialized='view') }}

/*
    Staging: privacy-safe YouTube comment timestamps (#1887).
    Grain: one row per (video_id, timestamp_seconds).
    Never contains commenter names, channel IDs, or comment text.
*/

select
    video_id::text                   as video_id,
    timestamp_seconds::integer       as timestamp_seconds,
    timestamp_label::text            as timestamp_label,
    mention_count::integer           as mention_count,
    snapshot_date::date              as snapshot_date,
    captured_at::timestamptz         as captured_at
from {{ source('bronze', 'bronze_youtube_comment_timestamp') }}
where video_id is not null
  and timestamp_seconds > 0
  and mention_count > 0
