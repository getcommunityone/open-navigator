{{ config(severity='error', tags=['data_quality', 'meeting_reading', 'jurisdictions']) }}

-- #3345: a read meeting whose own words name another place or date than the one we file it under, and nobody has
-- reviewed. Fix a wrong filing with a row in youtube_channel_attribution_override and rebuild, or record the review in
-- reviewed_meeting_metadata. Never widen the rule to make a row pass.
select c.video_id, c.jurisdiction_id, k.check_kind, c.place_heard, c.body_heard, c.event_date, c.date_heard, c.video_url
from {{ ref('meeting_metadata_check') }} as c
cross join lateral (values ('place', c.place_check), ('date', c.date_check)) as k (check_kind, result)
left join {{ ref('reviewed_meeting_metadata') }} as r on r.video_id = c.video_id and r.check_kind = k.check_kind
where k.result = 'differs' and r.video_id is null
