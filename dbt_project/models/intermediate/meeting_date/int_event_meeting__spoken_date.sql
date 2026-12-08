{{ config(materialized='table') }}

/*
    The date each of our own meeting transcripts states at its opening (#2271), for meeting_date_review.

    GRAIN: one row per video_id whose transcript (bronze_event_youtube_transcript, latest row per video) states a
    date in a meeting context (macros/spoken_meeting_date.sql).
*/

with

t as (
    select distinct on (video_id) video_id::text as video_id, raw_text
    from {{ source('bronze', 'bronze_event_youtube_transcript') }}
    where raw_text is not null and video_id is not null
    order by video_id, last_updated desc nulls last, id desc
),

matched as (
    select t.video_id, t.raw_text, {{ spoken_date_match('t.raw_text') }} as r
    from t
)

select
    video_id,
    {{ spoken_date_from_match('r') }}                  as spoken_meeting_date,
    {{ spoken_weekday_for_match('raw_text', 'r') }}    as spoken_weekday
from matched
where r is not null
