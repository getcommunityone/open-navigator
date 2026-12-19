{% macro topic_link_sync() -%}
{#-
    Post-hook for the incremental topic_transcript_link (#2510). Keeps it equal to a full rebuild without cutting
    quotes again:
      1. links no longer in int_transcript_keyword_topic (curated topics) are removed, except a link that a
         meeting_passage_speaker row still points at (#4582). That table holds a foreign key to this one and is
         protected, so it isn't rebuilt each night, and removing such a link would fail the whole build (one link did on
         2026-12-18). When meeting_passage_speaker is next built, its own sync drops the rows of recordings that left its
         input, and the link goes on the following run;
      2. state_code, jurisdiction_name and n_keyword_hits follow int_transcript_keyword_topic.
    On a first (non-incremental) build both are no-ops.
-#}
{%- set speaker = adapter.get_relation(database=this.database, schema=this.schema, identifier='meeting_passage_speaker') %}
delete from {{ this }} t
where not exists (
    select 1 from {{ ref('int_transcript_keyword_topic') }} l
    where l.topic_id::integer = t.topic_id and l.video_id = t.video_id
)
{%- if speaker is not none %}
  and not exists (
    select 1 from {{ speaker }} s
    where s.topic_transcript_link_id = t.topic_transcript_link_id
)
{%- endif %};

update {{ this }} t
set state_code = l.state_code,
    jurisdiction_name = l.jurisdiction_name,
    n_keyword_hits = l.n_phrase_hits
from {{ ref('int_transcript_keyword_topic') }} l
where l.topic_id::integer = t.topic_id
  and l.video_id = t.video_id
  and (t.state_code, t.jurisdiction_name, t.n_keyword_hits)
      is distinct from (l.state_code::text, l.jurisdiction_name::text, l.n_phrase_hits::integer)
{%- endmacro %}
