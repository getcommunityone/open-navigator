{{ config(materialized='ephemeral') }}

/*
    Recordings whose transcript we hold but whose video isn't in our own YouTube catalog (#2931): LocalView's, and a
    vendor's such as Granicus. Read by the hold-out lists (int_school_board_recording, int_not_a_meeting_recording),
    which used to check only the YouTube catalog and Open Publica, so these recordings were never checked.

    GRAIN: one row per video_id. Open Publica meetings are left out: the hold-out lists read them from meeting_openpublica.
    A recording with several transcripts takes its title and place from the longest, as in int_recorded_meeting.
*/

select distinct on (d.video_id)
    d.video_id::text                      as video_id,
    nullif(trim(d.event_title), '')       as title,
    nullif(trim(d.jurisdiction_name), '') as jurisdiction_name,
    nullif(trim(d.jurisdiction_type), '') as jurisdiction_type,
    nullif(trim(lv.channel_id), '')       as channel_id
from {{ ref('event_documents') }} as d
left join intermediate.int_localview_youtube_video_channels as lv on lv.video_id = d.video_id
where d.document_type = 'transcript'
    and nullif(trim(d.video_id), '') is not null
    and d.document_source is distinct from 'openpublica'
    and not exists (
        select 1 from {{ source('bronze', 'bronze_event_youtube') }} as b where b.video_id = d.video_id
    )
order by d.video_id, d.content_length desc nulls last
