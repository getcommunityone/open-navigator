{{ config(tags=['data_quality', 'topics'], severity='error') }}

-- #3716: topic_place_meeting reads the same meetings as topic_meeting_year (int_topic_meeting_key), so for every
-- state and topic the placed meetings are a subset of all of them: sum(topic_place_meeting.meetings) is at most the
-- topic_meeting_year total. Any row returned is a state and topic where the county map would count more meetings
-- than the number the site shows. Checked for the Tier 1 topics (topic_question, #3077), the ones
-- topic_place_reading's meets_floor reads. A topic the source no longer has keeps its old rows (delete+insert by
-- topic), so only (topic, state) pairs topic_meeting_year has are compared. A topic still in the source whose
-- meetings are all unplaced now also keeps old rows and can fail here: rebuild that topic's rows by hand.
-- Error, not warn: a failure means meets_floor can pass on a number the card doesn't show.

with placed as (
    select topic_id, state_code, sum(meetings) as placed_meetings
    from {{ ref('topic_place_meeting') }}
    where topic_id in (select topic_id from {{ ref('topic_question') }})
    group by topic_id, state_code
),

total as (
    select topic_id, state_code, sum(meetings) as total_meetings
    from {{ ref('topic_meeting_year') }}
    group by topic_id, state_code
)

select p.topic_id, p.state_code, p.placed_meetings, t.total_meetings
from placed as p
join total as t on t.topic_id = p.topic_id and t.state_code = p.state_code
where p.placed_meetings > t.total_meetings
