{{ config(tags=['data_quality', 'meeting_reading', 'privacy']) }}

-- A held-back side serves no quote, and the public view has no raw `quote` column (#3085). Any row returned is a
-- held-back side that still serves text, a served side with no text, or a raw quote column in public. Reason words
-- (#3581) are served only inside the served quote, and the raw reason_words column never reaches public.

select s.meeting_reading_side_id::text as problem
from {{ ref('meeting_reading_side') }} as s
where (s.quote_name_filter = 'held_back' and s.quote_served is not null)
   or (s.quote_name_filter <> 'held_back' and s.quote_served is null)
   or (s.reason_words_served is not null and (s.quote_served is null or strpos(s.quote_served, s.reason_words_served) = 0))

union all

select 'public.meeting_reading_side has a raw quote column'
from information_schema.columns
where table_schema = 'public' and table_name = 'meeting_reading_side' and column_name = 'quote'

union all

select 'public.meeting_reading_side has a raw reason_words column'
from information_schema.columns
where table_schema = 'public' and table_name = 'meeting_reading_side' and column_name = 'reason_words'
