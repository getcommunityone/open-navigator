-- #1292: the Overview's meetings list (topic_meeting) adds up to the meetings count (topic_meeting_year) for every
-- topic, state and year. Returns the cells where the two differ.
with listed as (
    select topic_id, state_code, meeting_year, count(*) as n
    from {{ ref('topic_meeting') }}
    group by 1, 2, 3
),

counted as (
    select topic_id, state_code, meeting_year, sum(meetings) as n
    from {{ ref('topic_meeting_year') }}
    group by 1, 2, 3
)

select coalesce(l.topic_id, c.topic_id) as topic_id, coalesce(l.state_code, c.state_code) as state_code,
       coalesce(l.meeting_year, c.meeting_year) as meeting_year, l.n as listed, c.n as counted
from listed as l
full outer join counted as c
    on c.topic_id = l.topic_id and c.state_code is not distinct from l.state_code and c.meeting_year = l.meeting_year
where l.n is distinct from c.n
