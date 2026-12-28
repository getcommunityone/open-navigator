{{ config(severity='error', tags=['privacy', 'clips']) }}

/*
#5432: no clip is from a school meeting (a student may be on video), from a recording that shows students at an event
or is not a meeting, shorter than 15 seconds, or without a YouTube video id.

Output: one row per offending clip.
*/

select c.event_decision_id, c.video_id, c.jurisdiction_name, c.body_name
from {{ ref('decision_clip') }} as c
where concat_ws(' ', c.jurisdiction_name, c.body_name) ~* 'school|board of education|\misd\M|unified|academy|student'
   or c.video_id in (select video_id from {{ ref('int_school_board_recording') }})
   or c.video_id in (select video_id from {{ ref('meeting_body_type') }} where body_type = 'school_board')
   or c.video_id in (select video_id from {{ ref('student_event_video') }})
   or c.video_id in (select video_id from {{ ref('int_not_a_meeting_recording') }})
   or c.event_meeting_id in
        (select event_meeting_id from {{ ref('event_meeting_type') }} where meeting_type ilike '%school%')
   or c.window_end_seconds - c.window_start_seconds < 15
   or c.video_id !~ '^[A-Za-z0-9_-]{11}$'
