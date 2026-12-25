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
      5. Place: state_code and jurisdiction_name follow event_documents, and state_code the reviewed correction when
         int_transcript_place_correction holds one (#5237).
      6. Scan log (#2660): every topic's current hash is recorded, so a topic with no matches isn't re-scanned next run.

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
set state_code = coalesce(pc.state_code, d.state_code),
    jurisdiction_name = d.jurisdiction_name
from {{ ref('event_documents') }} d
left join {{ ref('int_transcript_place_correction') }} pc on pc.video_id = d.video_id
where d.video_id = t.video_id
  and d.document_type = 'transcript'
  and (t.state_code, t.jurisdiction_name)
      is distinct from (coalesce(pc.state_code, d.state_code)::text, d.jurisdiction_name::text);

insert into {{ this.schema }}.int_transcript_keyword_topic_scan (topic_id, topic_keyword_hash, scanned_at)
select h.topic_id::text, h.topic_keyword_hash, '{{ run_started_at }}'::timestamptz
from {{ ref('int_topic_keyword_hash') }} h
on conflict (topic_id) do update
set topic_keyword_hash = excluded.topic_keyword_hash,
    scanned_at = excluded.scanned_at
where {{ this.schema }}.int_transcript_keyword_topic_scan.topic_keyword_hash is distinct from excluded.topic_keyword_hash
{%- endmacro %}

{% macro keyword_topic_scan_table() -%}
{#- #2660: one row per topic, the keyword hash it was last scanned with. Read by int_transcript_keyword_topic's
    changed_topic, written by keyword_topic_sync(). -#}
create table if not exists {{ this.schema }}.int_transcript_keyword_topic_scan (
    topic_id text primary key,
    topic_keyword_hash text not null,
    scanned_at timestamptz not null
)
{%- endmacro %}

{% macro keyword_scan_table() -%}
{#- #2620: the video scan log, one row per (video, vocabulary fingerprint). Read by int_transcript_keyword_topic's
    leg 1 and written by int_transcript_keyword_scan. Created here, before either model runs, so the topic model can
    read it on the very first run (an empty log means every transcript is unscanned). -#}
create table if not exists {{ this.schema }}.int_transcript_keyword_scan (
    video_id text not null,
    topic_keyword_hash text not null,
    doc_created_at timestamp not null,
    scanned_at timestamptz not null,
    content_length integer,
    primary key (video_id, topic_keyword_hash)
);

{#- #5193: a log made before content_length existed gets the column once, filled from the transcripts. LocalView
    transcripts scanned before their caption stamps were cleaned out (#4305, finished 2026-12-24 00:41 UTC) stay empty,
    so they are scanned again. -#}
do $$
begin
    if not exists (
        select 1 from pg_attribute
        where attrelid = '{{ this.schema }}.int_transcript_keyword_scan'::regclass
          and attname = 'content_length' and not attisdropped
    ) then
        alter table {{ this.schema }}.int_transcript_keyword_scan add column content_length integer;
        update {{ this.schema }}.int_transcript_keyword_scan s
        set content_length = d.content_length
        from {{ ref('event_documents') }} d
        where d.video_id = s.video_id
          and d.document_type = 'transcript'
          and d.created_at <= s.doc_created_at
          and not (d.document_source = 'localview' and s.scanned_at < '2026-12-24 00:41:00+00'::timestamptz);
    end if;
end
$$
{%- endmacro %}

{% macro keyword_scan_sync() -%}
{#- #2620: post-hook of int_transcript_keyword_scan. dbt's own table swap (a first build or --full-refresh) creates the
    table without a key, so the primary key is added if it is missing; log rows for transcripts that left
    event_documents are removed so the log stays equal to the transcript universe. -#}
do $$
begin
    if not exists (
        select 1 from pg_constraint
        where conrelid = '{{ this }}'::regclass and contype = 'p'
    ) then
        alter table {{ this }} add primary key (video_id, topic_keyword_hash);
    end if;
end
$$;

delete from {{ this }} s
where not exists (
    select 1 from {{ ref('event_documents') }} d
    where d.video_id = s.video_id and d.document_type = 'transcript' and d.content_tsv is not null
)
{%- endmacro %}
