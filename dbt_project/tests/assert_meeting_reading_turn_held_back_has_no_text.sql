{{ config(tags=['data_quality', 'meeting_reading', 'privacy']) }}

-- A held-back turn serves no text, a served turn has text, and neither the mart nor its public view carries the raw
-- turn text or the heard name (#3090). Any row returned is a problem.

select m.video_id || ' ' || m.turn_id as problem
from {{ ref('meeting_reading_turn') }} as m
where (m.text_filter = 'held_back' and m.text is not null)
   or (m.text_filter <> 'held_back' and m.text is null)
   or (m.speaker_role not in ('official', 'staff') and m.speaker_roster_confirmed)

union all

select table_schema || '.meeting_reading_turn has a raw column ' || column_name
from information_schema.columns
where table_name = 'meeting_reading_turn'
  and column_name in ('turn_text', 'speaker_name', 'heard_name', 'text_scrubbed', 'text_cut')
