{{ config(
    materialized='table', on_schema_change='fail', tags=['marts', 'serving', 'clips', 'reels'],
    contract={'enforced': true}
) }}

/*
    The still frame of a clip whose recording has no picture of its own: a video file on a city's meeting portal (#6055).
    GRAIN: one row per clip that has a frame. PK: reel_id. FK: reel_id -> reel.
    YouTube's and archive.org's clips aren't here: both serve a picture by the recording's id. The two
    sides of a decision are (#6095): they share a recording, so each has a frame of its own speaker.
    The frames are taken by python -m ingestion.meetings.reel_stills. GET /api/reels/stills/{reel_id}.jpg serves them.
*/

select
    r.reel_id,
    s.jpeg,
    s.width,
    s.height,
    s.fetched_at
from {{ ref('reel') }} as r
inner join {{ source('bronze', 'bronze_reel_still') }} as s
    on s.media_url = r.media_url
    and s.start_seconds = coalesce(r.clip_start_seconds, r.window_start_seconds)
where r.player = 'file'
    and s.jpeg is not null
