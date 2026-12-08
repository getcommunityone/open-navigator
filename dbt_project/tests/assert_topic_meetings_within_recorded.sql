-- #2596: a topic share is topic meetings / recorded meetings for the same state and year. A topic can't come up in
-- more meetings than were recorded, so any row here means the two marts count different meeting sets.
with t as (
    select topic_id, state_code, meeting_year, sum(meetings) as topic_meetings
    from {{ ref('topic_meeting_year') }}
    where state_code is not null
    group by topic_id, state_code, meeting_year
),
r as (
    select state_code, meeting_year, sum(recorded_meetings) as recorded_meetings
    from {{ ref('recorded_meeting_year') }}
    where state_code is not null
    group by state_code, meeting_year
)
select t.topic_id, t.state_code, t.meeting_year, t.topic_meetings, coalesce(r.recorded_meetings, 0) as recorded_meetings
from t
left join r on r.state_code = t.state_code and r.meeting_year = t.meeting_year
where t.topic_meetings > coalesce(r.recorded_meetings, 0)
