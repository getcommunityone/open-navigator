-- #5237: a topic meeting sits in the same state as the recorded meeting it is counted against. A row here puts it in one
-- state's topic count and another state's recorded meetings, so both shares are wrong.
select m.topic_meeting_id, m.video_id, m.state_code as topic_state, r.state_code as recorded_state
from {{ ref('topic_meeting') }} as m
inner join {{ ref('int_recorded_meeting') }} as r on r.video_id = m.meeting_key
where m.state_code is distinct from r.state_code
