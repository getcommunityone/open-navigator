{{
    config(
        materialized='table',
        tags=['intermediate', 'editions'],
        indexes=[
            {'columns': ['copy_id'], 'unique': True},
            {'columns': ['meeting_key']},
        ]
    )
}}

/*
    int_weekly_edition__meeting_copy: every id a recorded meeting goes by (#3511), so an analysis (meeting_browse), a
    recent-meeting row or a topic link on any copy reaches the meeting.

    GRAIN: one row per copy_id. PK: copy_id. The meeting_key itself, the copy the meeting row came from, and every
    meeting_source_map source id with that key. A copy id two meetings share (rare) goes to the meeting whose own key
    it is, else the first key, so a decision or topic link is never placed twice.
*/

with candidate as (
select m.meeting_key as copy_id, m.meeting_key from {{ ref('int_weekly_edition__meeting') }} as m
union
select m.video_id, m.meeting_key from {{ ref('int_weekly_edition__meeting') }} as m
union
select k.source_id::text, k.meeting_key::text
from {{ ref('meeting_source_map') }} as k
inner join {{ ref('int_weekly_edition__meeting') }} as m on m.meeting_key = k.meeting_key
)

select distinct on (copy_id) copy_id::text as copy_id, meeting_key::text as meeting_key
from candidate
order by copy_id, (copy_id = meeting_key) desc, meeting_key
