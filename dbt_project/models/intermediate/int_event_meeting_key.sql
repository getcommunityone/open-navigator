{{ config(materialized='view') }}

/*
int_event_meeting_key — maps a bronze analysis id to the served meeting it belongs to (#2691).

GRAIN : one row per bronze.bronze_events_analysis_ai.id whose video has a row in event_meeting.
PK    : analysis_source_id.

Why: bronze analysis ids are not stable. Reloading the analysis table hands out new ids,
and an old id can come back on a different video (id 4359 moved from RuJxS6JlkUw to
BxcDRyEMwCA on 2026-11-29). event_meeting keeps the id it first gave a video, so a child
extraction (event_decision, event_person, …) must find its meeting through the video,
never by copying the bronze id. Every child mart joins here for its analysis_id.

When a video has more than one event_meeting row (an older re-analysis appended before
#2691), the newest row wins.
*/

with meeting as (
    select distinct on (video_id)
        video_id,
        event_meeting_id
    from {{ ref('event_meeting') }}
    where video_id is not null
    order by video_id, extracted_at desc, event_meeting_id desc
)

select
    a.id::integer               as analysis_source_id,
    a.video_id::text            as video_id,
    m.event_meeting_id::integer as event_meeting_id
from {{ source('bronze', 'bronze_events_analysis_ai') }} a
join meeting m on m.video_id = a.video_id
