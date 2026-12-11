{{ config(tags=['data_quality', 'meeting_reading', 'privacy']) }}

-- The public view serves only the filtered quote (#3085): a held-back side has no quote_served, and public has no raw
-- `quote` column. Any row returned is a held-back side that still serves text, or a flagged side served.

select s.meeting_reading_side_id
from {{ ref('meeting_reading_side') }} as s
where (s.quote_name_filter = 'held_back' and s.quote_served is not null)
   or (s.quote_name_filter <> 'held_back' and s.quote_served is null)
