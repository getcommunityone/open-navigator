-- #4605: a place's list never shows one meeting twice. Rows returned = failures.
--   1. No platform row shares the place, the date and a known, equal body type with a transcribed meeting the list already
--      holds (place_transcribed_meeting). CivicPlus is left out: it lists files, and two boards can share a type (#5716).
--   2. No platform row's agenda or minutes are already attached to a recording on the list as its own (#5760).
select p.platform_meeting_id, p.jurisdiction_id, p.meeting_date, p.body_type, t.video_id
from {{ ref('place_platform_meeting') }} as p
inner join {{ ref('place_transcribed_meeting') }} as t
    on t.jurisdiction_id = p.jurisdiction_id
   and t.meeting_date = p.meeting_date
inner join {{ ref('meeting_body_type') }} as bt
    on bt.video_id = t.video_id
where bt.body_type = p.body_type
  and p.platform <> 'civicplus_agenda_center'

union all

select p.platform_meeting_id, p.jurisdiction_id, p.meeting_date, p.body_type, t.video_id
from {{ ref('place_platform_meeting') }} as p
inner join {{ ref('meeting_official_document') }} as d
    on d.jurisdiction_id = p.jurisdiction_id
   and d.document_url in (p.agenda_url, p.minutes_url)
   and d.is_this_meeting
inner join {{ ref('place_transcribed_meeting') }} as t
    on t.jurisdiction_id = d.jurisdiction_id
   and t.video_id = d.video_id
