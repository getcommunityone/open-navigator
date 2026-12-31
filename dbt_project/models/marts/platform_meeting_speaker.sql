{{ config(materialized='table', tags=['marts', 'meetings', 'platform_meetings'],
          indexes=[{'columns': ['video_id']}]) }}

/*
gold.platform_meeting_speaker — who the lettered voices of a platform's transcript are, in the form we may show (#5903).
One row per meeting and voice we can name. video_id is the key event_documents and event_meeting use for the recording.

Officials and staff are named in full only when that meeting's own agenda lists them. Everyone else is "First L.". A
student, anyone at a school body's meeting, a voice known by surname only and a voice nothing points to have no row.

SOURCE: stg_platform_speaker_name, platform_meeting.
*/

select
    md5(s.platform_meeting_id || '|' || s.speaker_label)::text  as platform_meeting_speaker_id,
    s.platform_meeting_id::text                                 as platform_meeting_id,
    (s.platform || ':' || s.meeting_uid)::text                  as video_id,
    s.speaker_label::text                                       as speaker_label,
    s.speaker_role::text                                        as speaker_role,
    s.speaker_display_name::text                                as speaker_display_name,
    s.speaker_title::text                                       as speaker_title,
    s.name_basis::text                                          as name_basis,
    s.first_heard_second::integer                               as first_heard_second,
    s.word_count::integer                                       as word_count,
    s.named_at::timestamptz                                     as named_at
from {{ ref('stg_platform_speaker_name') }} s
inner join {{ ref('platform_meeting') }} m on m.platform_meeting_id = s.platform_meeting_id
where s.speaker_display_name is not null
