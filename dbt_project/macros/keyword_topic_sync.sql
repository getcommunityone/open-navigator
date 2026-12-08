{% macro keyword_topic_sync() -%}
{#-
    Post-hook for the incremental int_transcript_keyword_topic (#2510). Keeps it equal to a full rebuild:

      1. Removals: links whose transcript left event_documents, lost its place, or is now a non-public recording
         (#1241) are removed.
      2. Re-scanned topics: links whose topic_keyword_hash no longer matches int_topic_keyword_hash (the topic's
         phrases or rule changed, or the topic is gone) are removed. The run re-scanned the topic and inserted its
         current links with the new hash.
      3. Re-fetched transcripts: links on a transcript whose event_documents row is newer than the link's
         doc_created_at, and that this run didn't touch, are removed (the run re-scanned that transcript).
      4. With --vars '{full_run: true}', every link this run didn't produce is removed.
      5. Place: state_code and jurisdiction_name follow event_documents.

    On a first (non-incremental) build every step is a no-op.
-#}
delete from {{ this }} t
where not exists (
        select 1 from {{ ref('event_documents') }} d
        where d.video_id = t.video_id and d.document_type = 'transcript' and d.state_code is not null
          and d.content_tsv is not null
      );

{#- #2552: a separate statement, not OR'd into the one above (an OR'd NOT EXISTS runs row by row). -#}
delete from {{ this }} t
where t.video_id in (
    select k.video_id from {{ ref('stg_jev__video_meeting_kind') }} k
    where k.meeting_kind not in ('government_meeting', 'town_hall')
);

delete from {{ this }} t
where not exists (
    select 1 from {{ ref('int_topic_keyword_hash') }} h
    where h.topic_id = t.topic_id and h.topic_keyword_hash = t.topic_keyword_hash
);

delete from {{ this }} t
using {{ ref('event_documents') }} d
where d.video_id = t.video_id
  and d.document_type = 'transcript'
  and d.created_at > t.doc_created_at
  and t._scanned_at < '{{ run_started_at }}'::timestamptz;

{% if var('full_run', false) %}
delete from {{ this }} t
where t._scanned_at < '{{ run_started_at }}'::timestamptz;
{% endif %}

update {{ this }} t
set state_code = d.state_code,
    jurisdiction_name = d.jurisdiction_name
from {{ ref('event_documents') }} d
where d.video_id = t.video_id
  and d.document_type = 'transcript'
  and (t.state_code, t.jurisdiction_name) is distinct from (d.state_code::text, d.jurisdiction_name::text)
{%- endmacro %}
