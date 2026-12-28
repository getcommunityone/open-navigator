{{ config(severity='error', tags=['privacy', 'clips']) }}

/*
#5432: no clip is from a school meeting (a student may be on video), from a recording that shows students at an event
or is not a meeting, shorter than 15 seconds, or without a YouTube video id. Playback stops 15 to 60 seconds after it
starts and never past the window; no moment appears twice; each meeting's clips are numbered 1, 2, 3 with no gap.

Output: one row per offending clip.
*/

with numbered as (
    select
        *,
        count(*) over (partition by video_id, window_start_seconds) as clips_at_moment,
        row_number() over (
            partition by event_meeting_id order by window_start_seconds, event_decision_id
        ) as expected_number
    from {{ ref('decision_clip') }}
)

select c.event_decision_id, c.video_id, c.jurisdiction_name, c.body_name
from numbered as c
where concat_ws(' ', c.jurisdiction_name, c.body_name) ~* 'school|board of education|\misd\M|unified|academy|student'
   or c.video_id in (select video_id from {{ ref('int_school_board_recording') }})
   or c.video_id in (select video_id from {{ ref('meeting_body_type') }} where body_type = 'school_board')
   or c.video_id in (select video_id from {{ ref('student_event_video') }})
   or c.video_id in (select video_id from {{ ref('int_not_a_meeting_recording') }})
   or c.event_meeting_id in
        (select event_meeting_id from {{ ref('event_meeting_type') }} where meeting_type ilike '%school%')
   or c.window_end_seconds - c.window_start_seconds < 15
   or c.video_id !~ '^[A-Za-z0-9_-]{11}$'
   or c.clip_end_seconds - c.window_start_seconds not between 15 and 60
   or c.clip_end_seconds > c.window_end_seconds
   or c.clips_at_moment > 1
   or c.meeting_clip_number <> c.expected_number
