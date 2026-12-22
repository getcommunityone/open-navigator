-- #3354: every decided item row must belong to an existing meeting_reading_vote and jurisdiction,
-- and must never include a school-board recording.
select
    d.meeting_decision_item_id,
    d.video_id,
    d.item_id,
    d.jurisdiction_id
from {{ ref('meeting_decision_item') }} as d
left join {{ ref('meeting_reading_vote') }} as v
  on v.video_id = d.video_id and v.item_id = d.item_id
left join {{ ref('jurisdictions') }} as j
  on j.jurisdiction_id = d.jurisdiction_id
left join {{ ref('int_school_board_recording') }} as sb
  on sb.video_id = d.video_id
where v.video_id is null
   or j.jurisdiction_id is null
   or sb.video_id is not null
