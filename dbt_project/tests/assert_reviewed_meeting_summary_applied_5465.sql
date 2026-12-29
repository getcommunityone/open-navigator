-- #5465: no served meeting still holds a summary a person found wrong (seed reviewed_meeting_summary).
select m.event_meeting_id, m.video_id
from {{ ref('event_meeting') }} m
join {{ ref('reviewed_meeting_summary') }} r
    on r.video_id = m.video_id
   and r.wrong_summary_md5 = md5(m.meeting_summary)
