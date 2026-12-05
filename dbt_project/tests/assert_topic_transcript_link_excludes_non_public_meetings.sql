/*
    Guard for #1241: topic_transcript_link (and every downstream topic count /
    caption / map / list) must not include recordings Jev screened as non-public
    meetings (government_other or not_government in meeting_video_kind).
*/
select
    l.topic_id,
    l.video_id,
    k.meeting_kind
from {{ ref('topic_transcript_link') }} as l
inner join {{ ref('meeting_video_kind') }} as k
    on k.video_id = l.video_id
where k.is_public_meeting is false
