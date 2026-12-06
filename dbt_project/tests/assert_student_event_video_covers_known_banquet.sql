/*
    Guard for #2021: the Hampton City Schools Academic Excellence Banquet recording, when it is in topic_transcript_link,
    must be in student_event_video (its passages named students). Returns a row (a failure) only when the recording is
    quoted and not listed; no row in topic_transcript_link means nothing to check.
*/
select distinct l.video_id
from {{ ref('topic_transcript_link') }} as l
where l.event_title ilike '%Academic Excellence Banquet%'
  and not exists (select 1 from {{ ref('student_event_video') }} as s where s.video_id = l.video_id)
