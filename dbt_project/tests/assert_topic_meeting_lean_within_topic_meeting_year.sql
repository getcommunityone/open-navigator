-- #2005: per (topic, state), lean readings never exceed dated meetings in
-- topic_meeting_year (both sides share the undated/future exclusion).

with lean as (
    select topic_id, state_code, count(*)::integer as lean_meetings
    from {{ ref('topic_meeting_lean') }}
    where state_code is not null
    group by 1, 2
),

tmy as (
    select topic_id, state_code, sum(meetings)::integer as state_meetings
    from {{ ref('topic_meeting_year') }}
    where state_code is not null
    group by 1, 2
)

select
    l.topic_id,
    l.state_code,
    l.lean_meetings,
    coalesce(t.state_meetings, 0) as state_meetings
from lean as l
left join tmy as t on t.topic_id = l.topic_id and t.state_code = l.state_code
where l.lean_meetings > coalesce(t.state_meetings, 0)
