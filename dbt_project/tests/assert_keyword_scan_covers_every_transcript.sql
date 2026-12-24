{#- #4582: while keyword_scan_batch is set, a run scans only part of the backlog on purpose, so the gap is a warning
    (topic-nightly runs in batches); a full run, with no batch, keeps the error. -#}
{{ config(
    severity=('warn' if var('keyword_scan_batch', none) is not none else 'error'),
    tags=['topic', 'transcript', 'keyword-fts', 'freshness'],
) }}

/*
#2620: after a keyword-topic build, every transcript video is in the scan log.

int_transcript_keyword_topic scans the transcripts int_transcript_keyword_scan doesn't hold. A transcript with no log row
after both models ran either wasn't scanned or wasn't logged (a topic run built without the scan model, or a transcript
that arrived between the two). Either way the next run scans it; this test names the gap so the nightly doesn't publish
topic shares on top of it.

Returns one row when any transcript video has no log row at its current created_at and length (#5193), with a count and an example.
*/

select
    count(*) as unlogged_videos,
    min(d.video_id) as example_video_id
from (
    select distinct on (e.video_id) e.video_id, e.created_at, e.content_length
    from {{ ref('event_documents') }} e
    where e.document_type = 'transcript'
      and e.video_id is not null
      and e.content_tsv is not null
    order by e.video_id, e.content_length desc nulls last
) d
where not exists (
    select 1 from {{ ref('int_transcript_keyword_scan') }} s
    where s.video_id = d.video_id
      and s.doc_created_at >= d.created_at
      and s.content_length = d.content_length
)
having count(*) > 0
