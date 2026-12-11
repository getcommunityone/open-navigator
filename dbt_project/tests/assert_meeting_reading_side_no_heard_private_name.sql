{{ config(tags=['data_quality', 'meeting_reading', 'privacy']) }}

-- No served quote from a public, resident or unknown speaker holds a full name the transcript heard on a non-official
-- turn of the same meeting (#3085). Any row returned is a leak. Official and staff quotes are exempt by design.

with heard as (
    select distinct
        t.video_id,
        regexp_replace(trim(t.speaker_name), '\s+', ' ', 'g') as heard_name
    from {{ ref('stg_meeting_pass2_turn') }} as t
    where t.speaker_name is not null
      and coalesce(t.role, '') not in ('official', 'staff')
      and trim(t.speaker_name) ~ '^\S+\s+\S+'
      and trim(t.speaker_name) !~* '^(mayor|chair|chairman|chairwoman|commissioner|council|dr|mr|mrs|ms|vice|judge|sheriff|speaker|unknown|resident|public|staff|official)\M'
)

select s.meeting_reading_side_id, h.video_id, h.heard_name
from {{ ref('meeting_reading_side') }} as s
join heard as h on h.video_id = s.video_id
where s.speaker_group not in ('official', 'staff')
  and s.quote_served is not null
  and regexp_replace(s.quote_served, '\s+', ' ', 'g') ilike '%' || h.heard_name || '%'
