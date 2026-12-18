-- #2005: lean_meetings never exceeds meetings on a place row (both counts use
-- the same dated meeting set after the dating filter is shared).

select
    topic_place_meeting_id,
    topic_id,
    jurisdiction_id,
    meetings,
    lean_meetings
from {{ ref('topic_place_meeting') }}
where lean_meetings > meetings
