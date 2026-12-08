{{ config(materialized='view', tags=['intermediate', 'events', 'transcripts']) }}

/*
int_event_video_keys (#2512): one (video_id -> event_id) row per video id the golden `event` mart knows.

Moved out of events_text_search so its incremental post-hook can re-link every transcript to the current event_id
without reading any transcript text (event.event_id is a ROW_NUMBER() surrogate renumbered on every build).

Unioning the URL-extracted id and the datasource_id lets the transcript join be a plain equality (hash) join instead
of an OR-join over the event mart.
*/

with events_with_datasource as (
    select
        event_id,
        datasource_id,
        case
            when video_url like '%youtube.com%' or video_url like '%youtu.be%'
            then regexp_replace(
                regexp_replace(video_url, '.*[?&]v=([^&]+).*', '\1'),  -- ?v= format
                '.*youtu\.be/([^?]+).*', '\1'                          -- youtu.be format
            )
        end as extracted_video_id
    from {{ ref('event') }}
    where video_url is not null
)

select distinct on (vid)
    vid as video_id,
    event_id
from (
    select extracted_video_id as vid, event_id from events_with_datasource where extracted_video_id is not null
    union all
    select datasource_id as vid, event_id from events_with_datasource where datasource_id is not null
) k
where vid is not null
order by vid, event_id
