-- #3178, #5155: for every topic and state, the meetings placed on a government must never exceed the state total in
-- topic_meeting_year. Placed as the API counts them (_FOUND_PLACES in api/routes/topic_question_readings.py): from
-- topic_meeting, by meeting_video_jurisdiction's government, in the meeting's own state, when a map can draw it.
-- It no longer reads topic_place_meeting, which no scheduled job rebuilds, so it runs every morning (topic_nightly).

with placed as (
    select t.topic_id, t.state_code, count(*) as placed_meetings
    from {{ ref('topic_meeting') }} as t
    join {{ ref('meeting_video_jurisdiction') }} as v on v.video_id = t.meeting_key
    join {{ ref('jurisdictions') }} as j
        on j.jurisdiction_id = v.jurisdiction_id and j.state_code = t.state_code
    where (j.jurisdiction_type = 'county' and j.geoid is not null)
       or (j.latitude is not null and j.longitude is not null)
    group by 1, 2
),

state_total as (
    select topic_id, state_code, sum(meetings) as state_meetings
    from {{ ref('topic_meeting_year') }}
    where state_code is not null
    group by 1, 2
)

select
    p.topic_id,
    p.state_code,
    p.placed_meetings,
    coalesce(s.state_meetings, 0) as state_meetings
from placed as p
left join state_total as s on s.topic_id = p.topic_id and s.state_code = p.state_code
where p.placed_meetings > coalesce(s.state_meetings, 0)
