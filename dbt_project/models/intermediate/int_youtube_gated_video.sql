{{
  config(
    materialized='view',
    tags=['intermediate', 'youtube', 'junk-gate']
  )
}}

/*
Videos that belong to a gated channel (#1771): one row per video_id of every channel
in int_youtube_gated_channel, from bronze.bronze_event_youtube.

Marts keyed by video_id anti-join this model (left join on video_id, keep rows
where the gated video_id is null).

A VIEW on purpose: bronze_event_youtube has a unique index on video_id, so an
anti-join on a handful of video_ids is an index probe, and a view can never be
older than the verdicts (a table would need rebuilding before every mart that
reads it).
*/

select
    b.video_id,
    g.channel_id
from {{ source('bronze', 'bronze_event_youtube') }} b
inner join {{ ref('int_youtube_gated_channel') }} g
    on g.channel_id = nullif(trim(b.channel_id), '')
where b.video_id is not null
  and b.video_id <> ''
