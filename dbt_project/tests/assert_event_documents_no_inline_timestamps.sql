{{ config(severity='error', tags=['event_documents', 'transcripts']) }}

/*
#4305: no served transcript opens with LocalView's "[0:04:18]" caption stamps, which split names and phrases in two.

An error since 2026-12-23, when the last of the older rows were rewritten (--vars '{strip_timestamps_batch: N}'). Output: one row with the number of transcripts left.
*/

select count(*) as stamped_transcripts
from {{ ref('event_documents') }} d
where d.document_source = 'localview'
  and {{ has_inline_timestamps('d.content') }}
having count(*) > 0
