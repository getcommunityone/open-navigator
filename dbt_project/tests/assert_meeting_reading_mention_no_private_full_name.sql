{{ config(tags=['data_quality', 'meeting_reading', 'privacy']) }}

-- No served mention of kind 'person' is a full name (#3264): it is "First L." (a lone initial after the first name).
-- Any row returned is a leak.
select meeting_reading_mention_id, video_id, mention_text
from {{ ref('meeting_reading_mention') }}
where mention_kind = 'person'
  and mention_text !~ '^[A-Z][A-Za-z''’\-]+ [A-Z]\.$'
