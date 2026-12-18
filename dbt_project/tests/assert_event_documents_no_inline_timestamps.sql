{{ config(severity='warn', tags=['event_documents', 'transcripts']) }}

/*
#4305: no served transcript opens with LocalView's "[0:04:18]" caption stamps, which split names and phrases in two.

Severity warn while rows built before #4305 are rewritten in batches (--vars '{strip_timestamps_batch: N}'); make it an
error once the count is 0. Output: one row with the number of transcripts left.
*/

select count(*) as stamped_transcripts
from {{ ref('event_documents') }} d
where d.document_source = 'localview'
  and {{ has_inline_timestamps('d.content') }}
having count(*) > 0
