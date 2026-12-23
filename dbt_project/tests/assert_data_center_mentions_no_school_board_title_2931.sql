-- #2931: no meeting on the data center list is a school board's, judged from its own title and place name, so a source the
-- hold-out list (int_school_board_recording) doesn't read can't slip through (AGENTS.md, "Minors and students").
-- Returns each such meeting.
select distinct m.video_id, m.meeting_title, m.jurisdiction_name
from {{ ref('data_center_meeting_mention') }} as m
where coalesce(m.meeting_title, '') ~* '(schools?\s+board|school\s+committee|board\s+of\s+ed)'
    or coalesce(m.jurisdiction_name, '') ~* '(school|\misd\M|\musd\M|board\s+of\s+ed)'
