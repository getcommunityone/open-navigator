-- #4605: a place's list never shows one meeting twice. No platform row shares the place, the date and a known, equal
-- body type with a transcribed meeting the list already holds (place_transcribed_meeting). Rows returned = failures.
select p.platform_meeting_id, p.jurisdiction_id, p.meeting_date, p.body_type, t.video_id
from {{ ref('place_platform_meeting') }} as p
inner join {{ ref('place_transcribed_meeting') }} as t
    on t.jurisdiction_id = p.jurisdiction_id
   and t.meeting_date = p.meeting_date
inner join {{ ref('meeting_body_type') }} as bt
    on bt.video_id = t.video_id
where bt.body_type = p.body_type
