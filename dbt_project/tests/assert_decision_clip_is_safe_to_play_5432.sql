{{ config(severity='error', tags=['privacy', 'clips']) }}

/*
#5432: no clip is from a school meeting (a student may be on video), from a recording that shows students at an event
or is not a meeting, shorter than 15 seconds, or without a YouTube video id. Playback stops 15 to 60 seconds after it
starts and never past the window; no moment appears twice; each meeting's clips are numbered 1, 2, 3 with no gap.
#5591: playback starts inside the window and never after the recording's last caption.
#5989: every clip starts where the recording's own timed words put its decision; no timed words, no clip.
#5949: playing on past the clip's own minute (discussion_end_seconds) never enters a youth moment.

It repeats every exclusion the model applies, reading the meeting and its linked government afresh, with the word
patterns from macros/decision_clip_minor_filters.sql.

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
),

youth_moment as (
    select m.video_id, w.window_start_seconds, w.window_end_seconds
    from {{ ref('stg_decision_media_anchor') }} as a
    inner join {{ ref('event_decision') }} as d
        on d.analysis_id = a.analysis_id and d.decision_id = a.decision_id
    inner join {{ ref('event_meeting') }} as m
        on m.event_meeting_id = a.analysis_id
    left join {{ ref('int_decision_spoken_start') }} as s
        on s.decision_media_anchor_id = a.decision_media_anchor_id
    cross join lateral (values
        (a.window_start_seconds, a.window_end_seconds),
        (s.spoken_start_seconds, s.spoken_end_seconds)
    ) as w(window_start_seconds, window_end_seconds)
    where concat_ws(' ', d.headline, d.outcome, d.decision_statement) ~* {{ decision_clip_youth_pattern() }}
      and w.window_start_seconds is not null
)

select c.event_decision_id, c.video_id, c.jurisdiction_name, c.body_name
from numbered as c
left join {{ ref('event_meeting') }} as m
    on m.event_meeting_id = c.event_meeting_id
left join {{ ref('event_meeting_jurisdiction') }} as mj
    on mj.event_meeting_id = c.event_meeting_id
left join {{ ref('jurisdictions') }} as j
    on j.jurisdiction_id = mj.jurisdiction_id
left join {{ ref('int_recording_last_caption') }} as lc
    on lc.video_id = c.video_id
where concat_ws(' ', c.jurisdiction_name, j.name, m.jurisdiction_name, c.body_name)
        ~* {{ decision_clip_school_name_pattern() }}
   or concat_ws(' ', m.jurisdiction_type, j.jurisdiction_type) ~* 'school'
   or concat_ws(' ', c.headline, c.outcome) ~* {{ decision_clip_youth_pattern() }}
   or exists (
       select 1 from youth_moment as y
       where y.video_id = c.video_id and y.window_start_seconds = c.window_start_seconds
   )
   or exists (
       select 1 from youth_moment as y
       where y.video_id = c.video_id
         and c.discussion_end_seconds > c.clip_end_seconds
         and y.window_start_seconds < c.discussion_end_seconds
         and y.window_end_seconds > c.clip_end_seconds
   )
   or c.discussion_end_seconds not between c.clip_end_seconds and c.window_end_seconds
   or c.video_id in (select video_id from {{ ref('int_school_board_recording') }})
   or c.video_id in (select video_id from {{ ref('meeting_body_type') }} where body_type = 'school_board')
   or c.video_id in (select video_id from {{ ref('student_event_video') }})
   or c.video_id in (select video_id from {{ ref('int_not_a_meeting_recording') }})
   or c.event_meeting_id in
        (select event_meeting_id from {{ ref('event_meeting_type') }} where meeting_type ilike '%school%')
   or c.window_end_seconds - c.window_start_seconds < 15
   or c.video_id !~ '^[A-Za-z0-9_-]{11}$'
   or c.clip_start_seconds is null
   or c.clip_start_seconds not between c.window_start_seconds and c.window_end_seconds
   or c.clip_start_seconds > lc.last_caption_seconds
   or lc.video_id is null
   or not exists (
       select 1 from {{ ref('int_decision_spoken_start') }} as s
       inner join {{ ref('event_decision') }} as d on d.analysis_id = s.analysis_id and d.decision_id = s.decision_id
       where d.event_decision_id::text = c.event_decision_id and s.spoken_start_seconds = c.clip_start_seconds
   )
   or c.clip_end_seconds - c.clip_start_seconds not between 15 and 60
   or c.clip_end_seconds > c.window_end_seconds
   or c.clips_at_moment > 1
   or c.meeting_clip_number <> c.expected_number
