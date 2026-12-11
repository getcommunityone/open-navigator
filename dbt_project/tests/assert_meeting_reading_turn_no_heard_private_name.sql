{{ config(tags=['data_quality', 'meeting_reading', 'privacy']) }}

-- No served turn text from a public, resident or unknown speaker holds a full name the transcript heard on a
-- non-official turn of the same meeting (#3090, #3085). Any row returned is a leak. Official and staff turns are exempt
-- by design (the heard-name cut still shortens a resident they name).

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

select m.video_id, m.turn_id, h.heard_name
from {{ ref('meeting_reading_turn') }} as m
join heard as h on h.video_id = m.video_id
where m.speaker_role not in ('official', 'staff')
  and m.text is not null
  and regexp_replace(m.text, '\s+', ' ', 'g') ilike '%' || h.heard_name || '%'
