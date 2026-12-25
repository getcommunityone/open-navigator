{% macro topic_link_sync() -%}
{#-
    Post-hook for the incremental topic_transcript_link (#2510). Keeps it equal to a full rebuild without cutting
    quotes again:
      1. links no longer in int_transcript_keyword_topic (curated topics) are removed. meeting_passage_speaker holds a
         foreign key to this table and isn't rebuilt each night, so its rows on those links go first (owner's yes,
         2026-12-23, #4667), with the recordings' meeting_passage_speaker_scan rows: the next speaker build then reads
         those recordings again, which brings back every passage that still holds.
         Safety stop: when more than 5% of the speaker rows (and more than 1,000) would go, something upstream is
         probably wrong. No speaker row is removed and their links stay too (assert_no_outdated_topic_link warns);
      2. state_code, jurisdiction_name and n_keyword_hits follow int_transcript_keyword_topic, and the state's full name
         follows a reviewed correction (#5237).
    On a first (non-incremental) build both are no-ops.
-#}
{%- set speaker = adapter.get_relation(database=this.database, schema=this.schema, identifier='meeting_passage_speaker') %}
{%- set scan = adapter.get_relation(database=this.database, schema=this.schema, identifier='meeting_passage_speaker_scan') %}
{%- if speaker is not none %}
with outdated as materialized (
    select s.meeting_passage_speaker_id, s.video_id
    from {{ speaker }} s
    join {{ this }} t on t.topic_transcript_link_id = s.topic_transcript_link_id
    where not exists (
        select 1 from {{ ref('int_transcript_keyword_topic') }} l
        where l.topic_id::integer = t.topic_id and l.video_id = t.video_id
    )
),
removable as materialized (
    select * from outdated
    where (select count(*) from outdated) <= greatest(1000, (select count(*) from {{ speaker }}) * 0.05)
)
{%- if scan is not none %},
rescan as (
    delete from {{ scan }} sc
    where sc.video_id in (select video_id from removable)
)
{%- endif %}
delete from {{ speaker }} s
where s.meeting_passage_speaker_id in (select meeting_passage_speaker_id from removable);
{% endif %}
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
      is distinct from (l.state_code::text, l.jurisdiction_name::text, l.n_phrase_hits::integer);

update {{ this }} t
set state = pc.state
from {{ ref('int_transcript_place_correction') }} pc
where pc.video_id = t.video_id
  and pc.state_code = t.state_code
  and t.state is distinct from pc.state
{%- endmacro %}
