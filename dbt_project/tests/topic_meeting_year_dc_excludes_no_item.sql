-- #2997: the home topic map counts data center meetings from topic_meeting_year. A meeting Jev read in full and found
-- no data center item (data_center_meeting_lean.excluded_no_item, #2987) is not one of them: per state, the data center
-- rows never count more meetings than the state's mentioned meetings that are not excluded. Returns the states that do.
with dc as (
    select topic_id from {{ ref('civicsearch_topic') }} where query_id = 'data-centers' limit 1
),
counted as (
    select y.state_code, sum(y.meetings) as meetings
    from {{ ref('topic_meeting_year') }} as y
    inner join dc on dc.topic_id = y.topic_id
    where y.state_code is not null
    group by 1
),
kept as (
    select nullif(trim(m.state_code), '') as state_code, count(distinct m.video_id) as meetings
    from {{ ref('data_center_meeting_mention') }} as m
    where m.meeting_date <= current_date
      and not exists (
          select 1 from {{ ref('data_center_meeting_lean') }} as l where l.video_id = m.video_id and l.excluded_no_item
      )
    group by 1
)
select c.state_code, c.meetings as counted, coalesce(k.meetings, 0) as kept
from counted as c
left join kept as k on k.state_code = c.state_code
where c.meetings > coalesce(k.meetings, 0)
