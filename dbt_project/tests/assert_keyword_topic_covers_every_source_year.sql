{{ config(severity='error', tags=['topic', 'transcript', 'keyword-fts', 'freshness']) }}

/*
#2620: no source may have transcripts in a year and no keyword-topic row at all for that year.

The topic tagger once skipped backfilled transcripts (those with a created_at older than the newest one it had tagged),
so a whole source-year could have transcripts in event_documents and not one topic row. Every topic's share of recorded
meetings then fell for that year, and a later fill showed as a rise. A source-year with a real number of transcripts and
no topic row for any topic means the tagger never scanned it.

Returns one row per (document_source, year) with at least 20 public placed transcript videos (the same floor the trend
rule uses for recorded meetings) and zero of them in int_transcript_keyword_topic. Recordings screened as not a public
meeting (#1241) are left out, as the tagger leaves them out. A source-year that is only that small stays under the floor.

#6004: while keyword_scan_batch is set (the topic nightly, #4582), a run leaves the oldest transcripts for later on purpose.
Then only the transcripts already scanned count toward the 20, so a source-year waiting its turn is not a failure.
assert_keyword_scan_covers_every_transcript names how many wait.
*/
{% set batched = var('keyword_scan_batch', none) is not none %}

with

transcript as (
    select distinct on (d.video_id)
        d.video_id,
        d.document_source,
        d.created_at,
        d.content_length,
        extract(year from d.event_date)::integer as meeting_year
    from {{ ref('event_documents') }} d
    where d.document_type = 'transcript'
      and d.video_id is not null
      and d.state_code is not null
      and d.content_tsv is not null
      and d.event_date is not null
      and not exists (
          select 1 from {{ ref('stg_jev__video_meeting_kind') }} k
          where k.video_id = d.video_id
            and k.meeting_kind not in ('government_meeting', 'town_hall')
      )
    order by d.video_id, d.content_length desc nulls last
),

tagged as (
    select distinct video_id from {{ ref('int_transcript_keyword_topic') }}
)

select
    t.document_source,
    t.meeting_year,
    count(*) as transcript_videos,
    count(tg.video_id) as tagged_videos
from transcript t
left join tagged tg on tg.video_id = t.video_id
{% if batched -%}
where exists (
    select 1 from {{ ref('int_transcript_keyword_scan') }} s
    where s.video_id = t.video_id
      and s.doc_created_at >= t.created_at
      and s.content_length = t.content_length
)
{% endif -%}
group by t.document_source, t.meeting_year
having count(*) >= 20
   and count(tg.video_id) = 0
