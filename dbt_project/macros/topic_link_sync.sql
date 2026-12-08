{% macro topic_link_sync() -%}
{#-
    Post-hook for the incremental topic_transcript_link (#2510). Keeps it equal to a full rebuild without cutting
    quotes again:
      1. links no longer in int_transcript_keyword_topic (curated topics) are removed;
      2. state_code, jurisdiction_name and n_keyword_hits follow int_transcript_keyword_topic.
    On a first (non-incremental) build both are no-ops.
-#}
delete from {{ this }} t
where not exists (
    select 1 from {{ ref('int_transcript_keyword_topic') }} l
    where l.topic_id::integer = t.topic_id and l.video_id = t.video_id
);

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
