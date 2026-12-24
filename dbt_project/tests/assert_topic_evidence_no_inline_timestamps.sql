{{ config(severity='warn', tags=['topic', 'transcript']) }}

-- #5193: no saved topic quote from a LocalView transcript holds a caption stamp ("[0:04:18]"). topic_quote_stamp_sync
-- removes them on every build of topic_transcript_link. Output: one row with the number of quotes left.

select count(*) as stamped_quotes
from {{ ref('topic_transcript_link') }} as t
where {{ has_quote_timestamps('t.evidence_passage') }}
  and exists (
      select 1 from {{ ref('event_documents') }} as d
      where d.video_id = t.video_id and d.document_type = 'transcript' and d.document_source = 'localview'
  )
having count(*) > 0
