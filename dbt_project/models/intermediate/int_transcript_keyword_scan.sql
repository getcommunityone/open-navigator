-- depends_on: {{ ref('int_transcript_keyword_topic') }}
{{
    config(
        materialized='incremental',
        incremental_strategy='delete+insert',
        unique_key=['video_id', 'topic_keyword_hash'],
        on_schema_change='append_new_columns',
        pre_hook=["{{ keyword_scan_table() }}"],
        post_hook=["{{ keyword_scan_sync() }}"],
        tags=['intermediate', 'browse', 'transcripts', 'topic', 'keyword-fts', 'incremental']
    )
}}
{%- set full_scan = (not is_incremental()) or var('full_run', false) -%}

/*
int_transcript_keyword_scan (#2620): the video scan log of the keyword topic tagger.

GRAIN: one row per (video_id, topic_keyword_hash). Primary key on both columns.

int_transcript_keyword_topic used to scan only the transcripts whose event_documents.created_at was newer than the
highest doc_created_at it had tagged. A backfill adds transcripts with an older created_at, so they were never scanned and
the topic's share of recorded meetings fell for the years they belong to, then looked like a rise when a later source
filled the gap (trend-measures.md). It now scans the transcripts this log doesn't hold.

The log has to say "scanned" for a video with NO topic match too, and int_transcript_keyword_topic has no row for such a
video, so its output can't be the log. This model records every transcript video the topic model could have scanned (the
same `doc` rule: the video's longest transcript with a content_tsv), whether or not it matched a topic.

COLUMNS
  video_id            the transcript video.
  topic_keyword_hash  md5 of every topic's int_topic_keyword_hash at scan time: the vocabulary the video was scanned
                      against. A topic added or edited later is re-scanned across all videos by the topic model's own
                      per-topic scan log (int_transcript_keyword_topic_scan), so a new vocabulary does not make a video
                      unscanned here.
  doc_created_at      the transcript's event_documents.created_at when scanned. A re-fetched transcript has a newer
                      created_at than its log row and is scanned again.
  scanned_at          start time of the dbt run that wrote the row.
  content_length      the transcript's length when scanned (#5193). Text cleaned in place keeps its created_at, so a
                      different length (or none on record) is what sends the video back for another scan.

ORDER: this model depends on int_transcript_keyword_topic, so a failed topic run leaves the videos unlogged and the next
run scans them again. Build them in one run (`dbt build --select int_transcript_keyword_topic
int_transcript_keyword_scan`). event_documents must not change between the two (the nightly builds it earlier).
The pre-hook creates the table if it is missing (the topic model reads it on its first run); the post-hook adds the
primary key after a dbt table swap and drops rows for transcripts that left event_documents.
--vars '{full_run: true}' re-logs every video, matching a full re-scan by the topic model.
*/

with

vocabulary as (
    select md5(coalesce(string_agg(h.topic_id || ':' || h.topic_keyword_hash, '|' order by h.topic_id), '')) as topic_keyword_hash
    from {{ ref('int_topic_keyword_hash') }} h
),

-- The video's chosen transcript, the same rule as int_transcript_keyword_topic's `doc`.
doc as (
    select distinct on (d.video_id)
        d.video_id,
        d.created_at,
        d.content_length
    from {{ ref('event_documents') }} d
    where d.document_type = 'transcript'
      and d.video_id is not null
      and d.content_tsv is not null
    order by d.video_id, d.content_length desc nulls last
)

select
    d.video_id::text                    as video_id,
    v.topic_keyword_hash::text          as topic_keyword_hash,
    d.created_at::timestamp             as doc_created_at,
    '{{ run_started_at }}'::timestamptz as scanned_at,
    d.content_length::integer           as content_length
from doc d
cross join vocabulary v
{% if not full_scan %}
where not exists (
    select 1 from {{ this }} s
    where s.video_id = d.video_id and s.doc_created_at >= d.created_at
      and s.content_length = d.content_length
)
-- #4582: with var keyword_scan_batch, the same videos the topic model scanned in this run.
{{ keyword_scan_batch(this, 'd.video_id') }}
{% endif %}
